import copy
import unittest
from super_professeur.sapiens_v7_socrates import _audit, _object, audit_archive, FAMILIES, RUN_ID, COMMIT


class Socrates(unittest.TestCase):
    def setUp(self):
        adapter='a'*64
        scores={k:dict(correct=0,total=t) for k,t in [('overall',56),('en',28),('fr',28)]+[(k,8) for k in FAMILIES]+[(f'{k}/{l}',4) for k in FAMILIES for l in ('en','fr')]}
        self.d=dict(run_id=RUN_ID,commit_sha=COMMIT,complete=True,weights_unchanged=True,optimizer_steps=0,initial_adapter_sha256=adapter,feedback_scores=copy.deepcopy(scores),model='fixture',runtime_matches_historical_r1=False)
        for k in ('training_performed','qualification_performed','training_enabled','evaluation_enabled','release_ready'): self.d[k]=False
        def records(n): return dict(suite_sha256='b'*64,adapter_sha256=adapter,records=[dict(id=f'{i:064x}',completed=True,output='N1*N2') for i in range(n)])
        self.f=dict(observations=records(56),scores=scores)
        self.b=dict(development=records(56),methods=records(20),summary=dict(adapter_sha256=adapter,step=0,development=dict(correct=10,total=56),methods=dict(correct=0,total=20)))
    def run_audit(self): return _audit(self.d,self.f,self.b)
    def test_locked(self):
        r=self.run_audit();self.assertFalse(r['release_ready']);self.assertFalse(r['independent_validation']);self.assertEqual(r['feedback']['correct'],0);self.assertEqual(r['observed_records'],132)
    def test_no_regrade(self): self.assertFalse(self.run_audit()['scores_independently_regraded'])
    def test_wrong_run(self):
        self.d['run_id']='1'
        with self.assertRaises(ValueError):self.run_audit()
    def test_activation(self):
        self.d['training_enabled']=True
        with self.assertRaises(ValueError):self.run_audit()
    def test_optimizer_bool(self):
        self.d['optimizer_steps']=False
        with self.assertRaises(ValueError):self.run_audit()
    def test_score_mismatch(self):
        self.f['scores']['overall']['correct']=1
        with self.assertRaises(ValueError):self.run_audit()
    def test_family_mismatch(self):
        self.f['scores']['flow']['correct']=1;self.d['feedback_scores']=copy.deepcopy(self.f['scores'])
        with self.assertRaises(ValueError):self.run_audit()
    def test_missing_record(self):
        self.f['observations']['records'].pop()
        with self.assertRaises(ValueError):self.run_audit()
    def test_duplicate_record(self):
        self.f['observations']['records'][1]=self.f['observations']['records'][0]
        with self.assertRaises(ValueError):self.run_audit()
    def test_bad_adapter(self):
        self.b['methods']['adapter_sha256']='c'*64
        with self.assertRaises(ValueError):self.run_audit()
    def test_archive_tampering(self):
        with self.assertRaises(ValueError):audit_archive(b'fake')
    def test_duplicate_json(self):
        with self.assertRaises(ValueError):_object([('x',1),('x',2)])
