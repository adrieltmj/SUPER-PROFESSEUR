import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
from super_professeur.main import create_app
from super_professeur.config import Settings
from super_professeur.adriel_cycle import scan, curate, restore, evaluate
from super_professeur.knowledge import Knowledge
from super_professeur.contracts import ModelResponse
from tools.athena_adriel import questions, reserved, references


class StudioTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.app = create_app(Settings(database=str(self.path/'db')))
        self.client = self.enterContext(TestClient(self.app)) if hasattr(self,'enterContext') else None
        if self.client is None:
            self.client = TestClient(self.app)
            self.client.__enter__()
            self.addCleanup(self.client.__exit__,None,None,None)

    def account(self, name):
        credentials = dict(username=name,password='local-testing-123')
        self.assertEqual(self.client.post('/auth/register',json=credentials).status_code,201)
        token = self.client.post('/auth/login',json=credentials).json()['access_token']
        return {'Authorization':'Bearer '+token}

    def test_practice(self):
        c = self.client
        url = '/adriel/practice'
        self.assertEqual(c.get('/adriel').status_code,200)
        self.assertEqual(c.get(url).status_code,401)
        h = self.account('learner1')
        rows = c.get(url,headers=h).json()
        self.assertEqual(len(rows),246)
        self.assertEqual(len({p['target'] for p in rows}),216)
        self.assertTrue(all('answer' not in p for p in rows))
        p,a,_ = next(questions())
        def submit(value):
            return c.post(url+'/'+p['id'],headers=h,json=dict(value=value)).json()
        self.assertIsNone(submit('incorrect')['answer'])
        self.assertEqual(submit('incorrect')['answer'],a)
        self.assertTrue(submit(a)['passed'])
        self.assertEqual(sum(x['tries'] for x in c.get(url,headers=h).json()),3)
        other = self.account('learner2')
        self.assertFalse(any(x['tries'] for x in c.get(url,headers=other).json()))

    def test_sources(self):
        kb = Knowledge(self.app.state.store)
        def fixture(t):
            return references(t,lambda u: {'results':[dict(doi='10.1000/a',title='Essai')]}
                              if 'openalex' in u else {'message':{'items':[]}})
        key, = scan(kb,'civil:1',fixture)['revisions']
        self.assertFalse(scan(kb,'civil:1',fixture)['revisions'])
        ref = next(d for d in kb.latest() if d.id==key)
        record = dict(reference=key,digest=ref.digest,reviewer='test',rights_checked=True,
                      evidence_checked=False,summary='Note initiale')
        with self.assertRaises(ValueError):
            curate(kb,record)
        record['evidence_checked'] = True
        note = curate(kb,record)
        curate(kb,dict(record,summary='Révision'))
        self.assertEqual(restore(kb,note,1),3)
        notes = self.client.get('/adriel/notes/civil:1',headers=self.account('reader')).json()
        self.assertEqual(notes[0]['body'],'Note initiale')
        def changed(t):
            r = fixture(t)
            next(iter(r['candidates'].values()))['text']='10.1000/a — Autre titre'
            return r
        self.assertEqual(scan(kb,'civil:1',changed)['conflicts'],[key])
        with self.assertRaises(ValueError):
            curate(kb,record)

    def test_benchmark_transport_only(self):
        class Fake:
            async def generate(self,request):
                return ModelResponse('invalid','fixture')
        output = self.path/'predictions.jsonl'
        report = asyncio.run(evaluate(Fake(),output))
        self.assertEqual(report['answered'],len(reserved()))
        self.assertEqual(report['passed'],0)
        self.assertFalse(report['mastery_certified'])
        self.assertEqual(len(output.read_text().splitlines()),72)
        with self.assertRaises(FileExistsError):
            asyncio.run(evaluate(Fake(),output))
