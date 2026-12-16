"""Run in a complete SUPER-PROFESSEUR checkout, with the native inspector."""
import unittest
from super_professeur.sapiens_v7_guard_integration import evaluate_reviewed
from super_professeur.sapiens_indexed import inspect

class NativeGuard(unittest.TestCase):
    def setUp(self):
        self.q = 'A pump delivers 12 ml/min for 5 minutes.'
        self.req = {'rate': {'unit': 'ml/min', 'domain': 'positive'}, 'time': {'unit': 'min', 'domain': 'positive'}}
        self.ev = [dict(field='rate', value='12', unit='ml/min', source='s1'), dict(field='time', value='5', unit='min', source='s2')]
        self.mapping = {'N1':'rate','N2':'time'}
    def check(self, raw, evidence=None, mapping=None):
        return evaluate_reviewed(self.q, raw, self.req, self.ev if evidence is None else evidence, self.mapping if mapping is None else mapping)
    def test_native_receipt(self):
        self.assertEqual(inspect('N1*N2',self.q)['answer'],'60')
        r=self.check('N1*N2');self.assertEqual(r['answer'],'60');self.assertFalse(r['semantic_verified']);self.assertFalse(r['neural_score_changed'])
    def test_wrong_claim(self):
        self.assertEqual(self.check('EXPR: N1*N2\nANSWER: 61')['status'],'abstain')
    def test_invalid_reference(self):
        self.assertEqual(self.check('N1*N3')['status'],'abstain')
    def test_missing(self):
        self.assertEqual(self.check('N1*N2', evidence=self.ev[:1])['reason'],'missing_evidence')
    def test_swapped(self):
        self.assertEqual(self.check('N1*N2',mapping={'N1':'time','N2':'rate'})['reason'],'quantity_mapping_mismatch')
