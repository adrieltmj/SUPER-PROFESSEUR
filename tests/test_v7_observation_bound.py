import copy
import unittest
from super_professeur.sapiens_v7_observation_bridge import digest, postprocess_bound


class BoundObservation(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(id='a'*64, question='12 ml/min for 5 minutes.', kind='method', expected='60'),
                     dict(id='b'*64, question='A pump runs.', kind='exact', expected='UNKNOWN')]
        self.report = dict(suite_sha256=digest(self.rows), adapter_sha256='d'*64,
                           records=[dict(id='a'*64, completed=True, output='N1*N2'),
                                    dict(id='b'*64, completed=True, output='UNKNOWN')])
        self.commit = digest(self.report)
        self.review = dict(question=self.rows[0]['question'], allow_percent=False,
                           requirements={'rate':dict(unit='ml/min',domain='positive'),'time':dict(unit='min',domain='positive')},
                           evidence=[dict(field='rate',value='12',unit='ml/min',source='s1'),dict(field='time',value='5',unit='min',source='s2')],
                           quantity_fields={'N1':'rate','N2':'time'})

    def run_bound(self, **overrides):
        args = dict(suite_rows=self.rows, suite_sha256=self.report['suite_sha256'],
                    adapter_sha256='d'*64, observations_sha256=self.commit, reviewed={'a'*64:self.review})
        args.update(overrides)
        return postprocess_bound(self.report, **args)

    def test_native_and_preserve(self):
        old = copy.deepcopy(self.report)
        r = self.run_bound()
        self.assertEqual(r['records'][0]['assisted']['answer'], '60')
        self.assertEqual(r['records'][1]['raw_output'], 'UNKNOWN')
        self.assertEqual(self.report, old)
        self.assertTrue(r['suite_commitment_matched'])
        self.assertTrue(r['observation_commitment_matched'])
        self.assertTrue(r['review_questions_matched'])
        self.assertFalse(r['source_authenticated'])
        self.assertFalse(r['neural_score_changed'])

    def test_changed_question(self):
        self.review['question'] = '12 books in each of 5 boxes.'
        with self.assertRaisesRegex(ValueError, 'review question mismatch'): self.run_bound()

    def test_changed_suite(self):
        self.rows[0]['expected'] = '61'
        with self.assertRaisesRegex(ValueError, 'commitment mismatch'): self.run_bound()

    def test_changed_raw(self):
        self.report['records'][0]['output'] = 'N2*N1'
        with self.assertRaisesRegex(ValueError, 'commitment mismatch'): self.run_bound()

    def test_reordered_suite(self):
        with self.assertRaises(ValueError): self.run_bound(suite_rows=self.rows[::-1])

    def test_duplicate_id(self):
        with self.assertRaises(ValueError): self.run_bound(suite_rows=[self.rows[0]]*2)

    def test_unsupported_kind(self):
        with self.assertRaisesRegex(ValueError, 'unsupported review scope'): self.run_bound(reviewed={'b'*64:self.review})

    def test_unreviewed(self):
        r = self.run_bound(reviewed={})
        self.assertEqual(r['candidate_count'], 0)
        self.assertEqual(len(r['records']), 2)

    def test_unknown_review_id(self):
        with self.assertRaises(ValueError): self.run_bound(reviewed={'e'*64:self.review})

    def test_wrong_commitment(self):
        with self.assertRaises(ValueError): self.run_bound(observations_sha256='0'*64)

    def test_wrong_adapter(self):
        with self.assertRaises(ValueError): self.run_bound(adapter_sha256='0'*64)

    def test_no_gold_assistance(self):
        self.rows[0]['expected'] = '999'
        self.report['suite_sha256'] = digest(self.rows)
        self.commit = digest(self.report)
        self.assertEqual(self.run_bound()['records'][0]['assisted']['answer'], '60')
