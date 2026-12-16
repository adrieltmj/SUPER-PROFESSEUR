import unittest
from super_professeur.sapiens_v7_numeric_bridge import recover

Q = 'A pump delivers 12 ml/min for 5 minutes.'
def inspector(expr, question):
    if expr == 'N1*N2':
        return {'status': 'candidate', 'arithmetic_checked': True, 'answer': '60'}
    if expr == 'N1/N2':
        return {'status': 'candidate', 'arithmetic_checked': True, 'answer': '12/5'}
    raise ValueError('unknown or unsupported expression')

class TestBridge(unittest.TestCase):
    def call(self, raw, **kwargs): return recover(Q, raw, inspector, **kwargs)
    def test_expression(self): self.assertEqual(self.call('N1*N2')['answer'], '60')
    def test_existing_format(self): self.assertEqual(self.call('EXPR: N1*N2\nANSWER: 60')['status'], 'candidate')
    def test_mismatch(self): self.assertEqual(self.call('EXPR: N1*N2\nANSWER: 61')['reason'], 'inconsistent_claim')
    def test_semantic_uncertainty(self):
        r=self.call('N1/N2'); self.assertEqual(r['status'],'candidate'); self.assertFalse(r['semantic_verified']); self.assertFalse(r['eligible_for_teaching_as_fact'])
    def test_raw_retained(self): self.assertEqual(self.call('N1*N2')['raw_output'],'N1*N2')
    def test_no_score_change(self): self.assertFalse(self.call('N1*N2')['neural_score_changed'])
    def test_unknown_kind(self): self.assertEqual(self.call('100',kind='exact')['status'],'abstain')
    def test_invalid_refs(self):
        for x in ('N100','N103','N129','N1O3P2560','N1*N99','N1N2','N4','N1+N2','N1/0'):
            with self.subTest(x=x): self.assertEqual(self.call(x)['status'],'abstain')
    def test_injection(self): self.assertEqual(self.call('__import__("os")')['status'],'abstain')
    def test_unchecked(self): self.assertEqual(recover(Q,'N1*N2',lambda *_:{'status':'candidate','answer':'60'})['status'],'abstain')
    def test_extra_lines(self): self.assertEqual(self.call('EXPR: N1*N2\nANSWER: 60\nextra')['status'],'abstain')
    def test_bounds(self): self.assertEqual(self.call('N1*'*400)['status'],'abstain')
    def test_no_inspector_for_garbage(self):
        calls=[]; recover(Q,'N1O3P2560',lambda *a:calls.append(a)); self.assertEqual(calls,[])

if __name__=='__main__': unittest.main()
