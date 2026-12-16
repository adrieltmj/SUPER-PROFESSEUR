import unittest
from super_professeur.sapiens_v7_socrates_protocol import prepare, digest, STRATA


class SocratesProtocol(unittest.TestCase):
    def setUp(self):
        self.rows=[]
        for s in STRATA:
            for l in ('en','fr'):
                for i in range(4):
                    label=f'{s}-{l}-{i}'
                    row=dict(group=f'{s}-{l}-{i//2}',question=f'Fixture question {label}',prompt=f'Fixture prompt {label}',expected='7',split='final',stratum=s,language=l,kind='exact',critical=i==0)
                    row['id']=digest(row);self.rows.append(row)
    def run_plan(self, **kw):
        args=dict(suite_sha256=digest(self.rows),baseline_sha256='a'*64,candidate_sha256='b'*64,runtime_sha256='c'*64,review_sha256='d'*64)
        args.update(kw);return prepare(self.rows,**args)
    def edit(self, i, **kw):
        r=self.rows[i];r.pop('id');r.update(kw);r['id']=digest(r)
    def test_blind_payload(self):
        r=self.run_plan();self.assertEqual(len(r['inference_payload']),56)
        self.assertTrue(all(set(x)=={'id','prompt'} for x in r['inference_payload']))
        self.assertEqual(r['manifest']['prompt_payload_sha256'],digest(r['inference_payload']))
        self.assertEqual(r['manifest_sha256'],digest(r['manifest']))
    def test_locks(self):
        m=self.run_plan()['manifest']
        for key in ('external_suite_validated','independent_review_verified','semantic_independence_verified','execution_authorized','qualification_performed','release_ready'):self.assertIs(m[key],False)
    def test_thresholds(self):
        self.assertEqual(self.run_plan()['manifest']['thresholds'],dict(min_bucket_percent=80,min_complete_group_percent=80,max_previous_correct_losses=0,min_new_correct=1,max_critical_failures=0))
    def test_same_adapter(self):
        with self.assertRaises(ValueError):self.run_plan(candidate_sha256='a'*64)
    def test_bad_hash(self):
        with self.assertRaises(ValueError):self.run_plan(review_sha256='bad')
    def test_changed_suite(self):
        sha=digest(self.rows);self.edit(0,expected='8')
        with self.assertRaises(ValueError):self.run_plan(suite_sha256=sha)
    def test_changed_row(self):
        self.rows[0]['expected']='8'
        with self.assertRaises(ValueError):self.run_plan()
    def test_duplicate_question(self):
        self.edit(1,question=self.rows[0]['question'].upper())
        with self.assertRaises(ValueError):self.run_plan()
    def test_duplicate_prompt(self):
        self.edit(1,prompt=self.rows[0]['prompt'])
        with self.assertRaises(ValueError):self.run_plan()
    def test_group_crosses_bucket(self):
        self.edit(0,group=self.rows[4]['group']);self.edit(4,group='arithmetic-en-0')
        with self.assertRaises(ValueError):self.run_plan()
    def test_unbalanced(self):
        self.edit(0,stratum='science')
        with self.assertRaises(ValueError):self.run_plan()
    def test_no_critical(self):
        for i in range(len(self.rows)):self.edit(i,critical=False)
        with self.assertRaises(ValueError):self.run_plan()
    def test_no_indexed_target(self):
        self.edit(0,kind='indexed')
        with self.assertRaises(ValueError):self.run_plan()
    def test_assisted_field(self):
        self.edit(0,assisted=True)
        with self.assertRaises(ValueError):self.run_plan()
    def test_deterministic(self):
        self.assertEqual(self.run_plan(),self.run_plan())
