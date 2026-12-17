import bisect
import itertools
import json
import math
from pathlib import Path
import random
import statistics
import tempfile
import unittest
from tools import adriel_advanced as a


class Advanced(unittest.TestCase):
    def test_algorithms(self):
        rng = random.Random(901)
        for _ in range(100):
            seq = [rng.randrange(-8,9) for _ in range(rng.randrange(2,15))]
            data = sorted(seq)
            for x in range(-10,11):
                self.assertEqual(a.lower_bound(data,x),bisect.bisect_left(data,x))
            for k in range(1,len(seq)+1):
                self.assertEqual(a.windows(seq,k),[max(seq[i:i+k]) for i in range(len(seq)-k+1)])
            m,v = a.running_stats(iter(seq))
            self.assertAlmostEqual(m,statistics.mean(seq))
            self.assertAlmostEqual(v,statistics.variance(seq))
            items = [(rng.randint(1,6),rng.randint(-2,12)) for _ in range(7)]
            budget = rng.randrange(15)
            expected = max(sum(v for c,v in part) for n in range(8)
                           for part in itertools.combinations(items,n) if sum(c for c,v in part)<=budget)
            self.assertEqual(a.pack(items,budget),expected)
        self.assertEqual(a.lower_bound([],5),0)
        for fn,args in [(a.running_stats,([3],)),(a.windows,([1],0)),(a.pack,([(0,1)],5))]:
            with self.assertRaises(ValueError):
                fn(*args)

    def test_graphs(self):
        self.assertEqual(a.schedule({'c':['a','a','b'],'b':['a'],'a':[]}),['a','b','c'])
        for graph,message in [({'a':['b']},'inconnu'),({'a':['a']},'Cycle')]:
            with self.assertRaisesRegex(ValueError,message):
                a.schedule(graph)
        edges = list(itertools.permutations(range(3),2))
        for bits in itertools.product([False,True],repeat=6):
            graph = {i:[] for i in range(3)}
            for (i,j),present in zip(edges,bits):
                if present:
                    graph[i].append(j)
            for u,v in itertools.product(range(3),repeat=2):
                path = a.shortest(graph,u,v)
                expected = 0 if u==v else 1 if v in graph[u] else 2 if any(v in graph[w] for w in graph[u]) else None
                self.assertEqual(len(path)-1 if path else None,expected)
                if path:
                    self.assertEqual((path[0],path[-1]),(u,v))
                    self.assertTrue(all(y in graph[x] for x,y in zip(path,path[1:])))

    def test_reasoning(self):
        answers = {name:reply for _,name,_,_,reply in a.records()}
        triples = [(x,y,z) for x,y,z in itertools.product([False,True],repeat=3)
                   if sum((x,y,z))==1 and x==y and y!=z and z==(not x and not y)]
        self.assertEqual(triples,[(False,False,True)])
        self.assertIn('(faux, faux, vrai)',answers['logic'])
        times=[8,7,6,5,4]
        optimum=min(max(sum(s),sum(times)-sum(s)) for n in range(6) for s in itertools.combinations(times,n))
        self.assertIn(f'{optimum} h',answers['partition'])
        self.assertIn('8 jours',answers['precedence'])
        self.assertIn('4 h',answers['assignment'])
        self.assertIn('9,5',answers['inconsistent'])
        self.assertIn('passe à 8',answers['routing'])
        self.assertIn(f'{100*(1-(54/18)/(40/10)):.0f} %',answers['sampling'])
        self.assertIn(f'{100*((840/240)/(900/300)-1):.1f}'.replace('.',','),answers['energy_trial'])
        self.assertIn(f'+{statistics.mean([4,3,-1])} points',answers['ablation'])
        self.assertIn('17 pour',answers['bias'])
        self.assertIn('AB et BA',answers['cross_over'])
        self.assertIn('par identifiant',answers['leakage'])

    def test_proof_examples(self):
        for n in range(1,101):
            self.assertEqual(sum(range(1,2*n,2)),n*n)
            self.assertGreaterEqual(n+9/n,6)
            self.assertAlmostEqual(math.sqrt(n+1)-math.sqrt(n),1/(math.sqrt(n+1)+math.sqrt(n)))
            self.assertEqual(n*n%2,n%2)
        self.assertEqual(len({i%12 for i in range(13)}),12)
        self.assertEqual(max(abs(2*x/100-1) for x in range(101)),1)

    def test_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'a'
            info=a.build_advanced(path)
            self.assertEqual(info,a.build_advanced(Path(tmp)/'b'))
            self.assertEqual(info['examples'],702)
            lines=[json.loads(s) for s in (path/'candidate.jsonl').read_text(encoding='utf8').splitlines()]
            self.assertEqual({s['target'] for s in lines},set(a.TARGETS))
            for fn,_,_ in a.CODE:
                row=next(s for s in lines if s['family']=='advanced-'+fn.__name__)
                self.assertEqual(row['messages'][2]['content'].split('~~~')[1], 'python\n'+a.inspect.getsource(fn).strip()+'\n')
            with self.assertRaises(FileExistsError):
                a.build_advanced(path)
