import copy
import unittest
from super_professeur.sapiens_v7_observation_bridge import postprocess, digest

class ObservationBridge(unittest.TestCase):
    def setUp(self):
        self.ids=['a'*64,'b'*64]
        self.report=dict(suite_sha256='c'*64,adapter_sha256='d'*64,records=[
            dict(id=self.ids[0],completed=True,output='N1*N2'),
            dict(id=self.ids[1],completed=True,output='N103')])
        self.review=dict(question='12 ml/min for 5 minutes.',allow_percent=False,
            requirements={'rate':dict(unit='ml/min',domain='positive'),'time':dict(unit='min',domain='positive')},
            evidence=[dict(field='rate',value='12',unit='ml/min',source='s1'),dict(field='time',value='5',unit='min',source='s2')],
            quantity_fields={'N1':'rate','N2':'time'})
    def run_bridge(self, reviewed=None, **overrides):
        args=dict(suite_sha256='c'*64,adapter_sha256='d'*64,expected_ids=self.ids,
                  reviewed={} if reviewed is None else reviewed)
        args.update(overrides)
        return postprocess(self.report,**args)
    def test_reviewed_native(self):
        old=copy.deepcopy(self.report)
        r=self.run_bridge({self.ids[0]:self.review})
        self.assertEqual(r['records'][0]['assisted']['answer'],'60')
        self.assertEqual(r['records'][1]['assisted']['reason'],'external_review_required')
        self.assertEqual(r['candidate_count'],1)
        self.assertEqual(r['observations_sha256'],digest(old))
        self.assertEqual(self.report,old)
        self.assertEqual(r['model_calls'],0)
        for k in ('neural_score_changed','source_authenticated','semantic_verified','training_performed','qualification_performed','eligible_for_teaching_as_fact'):
            self.assertIs(r[k],False)
    def test_unreviewed(self):
        r=self.run_bridge(); self.assertEqual(r['candidate_count'],0)
        self.assertEqual([x['raw_output'] for x in r['records']],['N1*N2','N103'])
    def test_invalid_expression(self):
        r=self.run_bridge({self.ids[1]:self.review}); self.assertEqual(r['candidate_count'],0)
    def test_incorrect_claim(self):
        self.report['records'][0]['output']='EXPR: N1*N2\nANSWER: 61'
        self.assertEqual(self.run_bridge({self.ids[0]:self.review})['records'][0]['assisted']['reason'],'inconsistent_claim')
    def test_missing_data(self):
        self.review['evidence'].pop()
        self.assertEqual(self.run_bridge({self.ids[0]:self.review})['records'][0]['assisted']['reason'],'missing_evidence')
    def test_swapped_ids(self):
        with self.assertRaises(ValueError): self.run_bridge(expected_ids=self.ids[::-1])
    def test_suite_mismatch(self):
        with self.assertRaises(ValueError): self.run_bridge(suite_sha256='e'*64)
    def test_adapter_mismatch(self):
        with self.assertRaises(ValueError): self.run_bridge(adapter_sha256='e'*64)
    def test_incomplete(self):
        self.report['records'][0]['completed']=False
        with self.assertRaises(ValueError): self.run_bridge()
    def test_duplicate_ids(self):
        with self.assertRaises(ValueError): self.run_bridge(expected_ids=[self.ids[0]]*2)
    def test_missing_record(self):
        self.report['records'].pop()
        with self.assertRaises(ValueError): self.run_bridge()
    def test_extra_gold_label(self):
        self.review['expected']='60'
        with self.assertRaises(ValueError): self.run_bridge({self.ids[0]:self.review})
    def test_unexpected_review(self):
        with self.assertRaises(ValueError): self.run_bridge({'e'*64:self.review})
    def test_raw_budget(self):
        self.report['records'][0]['output']='x'*1025
        with self.assertRaises(ValueError): self.run_bridge()
    def test_changed_output_hash(self):
        one=self.run_bridge(); self.report['records'][0]['output']='N2*N1'
        two=self.run_bridge(); self.assertNotEqual(one['observations_sha256'],two['observations_sha256'])
    def test_nonboolean_permission(self):
        self.review['allow_percent']=1
        with self.assertRaises(ValueError): self.run_bridge({self.ids[0]:self.review})
