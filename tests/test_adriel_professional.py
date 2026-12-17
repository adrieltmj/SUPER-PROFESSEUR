from concurrent.futures import ThreadPoolExecutor
import itertools
import json
from pathlib import Path
import sqlite3
import statistics
import tempfile
import threading
import unittest
from unittest.mock import patch
from tools import adriel_professional as p


class Professional(unittest.TestCase):
    def test_examples(self):
        # Only the eight local, developer-authored snippets, never model responses.
        for _,fn,_,_,example in p.CODE:
            with self.subTest(name=fn.__name__):
                source = p.inspect.getsource(fn)
                exec(compile(source+'\n'+example,fn.__name__,'exec',optimize=0),{})

    def test_debug(self):
        with self.assertRaises(ValueError):
            p.transpose([[1,2],[3]])
        for total in range(65):
            for n in range(1,16):
                shares = p.allocate(total,n)
                self.assertEqual((sum(shares),len(shares)),(total,n))
                self.assertLessEqual(max(shares)-min(shares),1)
        with self.assertRaises(ValueError):
            p.allocate(5,0)
        stream=itertools.count()
        self.assertEqual(next(p.batches(stream,3)),[0,1,2])
        self.assertEqual(next(stream),3)

    def test_reordering(self):
        events=[('x',1,'a'),('x',2,'b'),('x',1,'a'),('y',3,'c')]
        for perm in itertools.permutations(events):
            self.assertEqual(p.reconcile(perm),{'x':(2,'b'),'y':(3,'c')})
            with self.assertRaises(ValueError):
                p.reconcile([*perm,('x',1,'other')])

    def test_interruption(self):
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/'record'
            p.atomic_json(file,[1])
            with self.assertRaises(ValueError):
                p.atomic_json(file,[float('nan')])
            with patch('os.replace',side_effect=OSError('simulated interruption')):
                with self.assertRaises(OSError):
                    p.atomic_json(file,[2])
            self.assertEqual(file.read_bytes(),b'[1]')
            self.assertEqual(list(Path(tmp).iterdir()),[file])

    def test_reserve(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'stock.db'
            db=sqlite3.connect(path)
            try:
                db.execute('CREATE TABLE stock(sku TEXT PRIMARY KEY, units INTEGER)')
                db.execute("INSERT INTO stock VALUES ('x',3)")
                db.commit()
                barrier=threading.Barrier(2,timeout=5)
                def worker(_):
                    conn=sqlite3.connect(path)
                    try:
                        barrier.wait()
                        return p.reserve(conn,'x',2)
                    finally:
                        conn.close()
                with ThreadPoolExecutor(2) as pool:
                    self.assertEqual(sorted(pool.map(worker,range(2))),[False,True])
                self.assertEqual(db.execute('SELECT units FROM stock').fetchone(),(1,))
                with self.assertRaises(ValueError):
                    p.reserve(db,'x',-1)
            finally:
                db.close()

    def test_calculations(self):
        answers={name:a for _,name,_,_,a in p.lessons()}
        self.assertIn(f'{statistics.mean([14,16])-statistics.mean([10,16])} unités',answers['drift'])
        reduction=statistics.median(100*(x-y)/x for x,y in zip([20,21,100],[18,19,98]))
        self.assertIn(f'{reduction:.2f}'.replace('.',','),answers['runtime'])
        self.assertIn(f'= {31-24-23+20} pièces',answers['factorial'])
        self.assertIn(f'd = {2*3/1.5:g}',answers['counterweight'])
        self.assertIn(f'{(6-4)*5} places',answers['buffer'])
        self.assertIn(f'{(8-2)*12-30} J',answers['energy'])

    def test_preservation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            prior=p.build_advanced(root/'source')
            report=p.export(root/'one')
            self.assertEqual(report,p.export(root/'two'))
            self.assertEqual(report['source_sha256'],prior['sha256'])
            def load(folder):
                return {r['id']:r for r in map(json.loads,(root/folder/'candidate.jsonl').read_text(encoding='utf8').splitlines())}
            old,new=load('source'),load('one')
            self.assertEqual((len(old),len(new)),(702,722))
            self.assertEqual(old,{i:new[i] for i in old})
            with self.assertRaises(FileExistsError):
                p.export(root/'one')
