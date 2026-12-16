"""Additional offline adversarial checks, not independent neural qualification."""
import unittest
from fractions import Fraction
from super_professeur.sapiens_v7_pipeline import evaluate
from super_professeur.sapiens_v7_numeric_bridge import expression_plan
from super_professeur.sapiens_v7_logic import verify_plan
from super_professeur.sapiens_v7_science import protocol,audit

class Qualification(unittest.TestCase):
    def setUp(self):
        self.q='A pump delivers 12 ml/min for 5 minutes.'
        self.req={'rate':{'unit':'ml/min','domain':'positive'},'time':{'unit':'min','domain':'positive'}}
        self.ev=[dict(field='rate',value='12',unit='ml/min',source='s1'),dict(field='time',value='5',unit='min',source='s2')]
        self.mapping={'N1':'rate','N2':'time'}
        self.receipt=[dict(id='N1',value='12',span=[16,18]),dict(id='N2',value='5',span=[30,31])]
    def run_case(self, **changes):
        report=dict(status='candidate',arithmetic_checked=True,answer='60',quantities=self.receipt)
        report.update(changes.pop('report',{}))
        args=dict(question=self.q,raw='N1*N2',requirements=self.req,evidence=self.ev,quantity_fields=self.mapping,inspector=lambda *_:report)
        args.update(changes);return evaluate(**args)
    def test_valid_receipt(self): self.assertEqual(self.run_case()['answer'],'60')
    def test_swapped_multiplication(self): self.assertEqual(self.run_case(quantity_fields={'N1':'time','N2':'rate'})['reason'],'quantity_mapping_mismatch')
    def test_missing_receipt(self): self.assertEqual(self.run_case(report={'quantities':None})['reason'],'missing_quantity_receipt')
    def test_false_value(self): self.assertEqual(self.run_case(report={'quantities':[self.receipt[0]|{'value':'13'},self.receipt[1]]})['reason'],'invalid_quantity_receipt')
    def test_false_span(self): self.assertEqual(self.run_case(report={'quantities':[self.receipt[0]|{'span':[0,2]},self.receipt[1]]})['reason'],'invalid_quantity_receipt')
    def test_duplicate_id(self): self.assertEqual(self.run_case(report={'quantities':[self.receipt[0],self.receipt[1]|{'id':'N1'}]})['reason'],'invalid_quantity_receipt')
    def test_overlap(self): self.assertEqual(self.run_case(report={'quantities':[self.receipt[0],self.receipt[1]|{'span':[17,18]}]})['reason'],'invalid_quantity_receipt')
    def test_boolean_span(self): self.assertEqual(self.run_case(report={'quantities':[self.receipt[0]|{'span':[False,18]},self.receipt[1]]})['reason'],'invalid_quantity_receipt')
    def test_receipt_without_mapped_label(self): self.assertEqual(self.run_case(report={'quantities':self.receipt[:1]})['reason'],'quantity_mapping_mismatch')
    def test_preserves_neural_failure(self):
        r=self.run_case();self.assertEqual(r['raw_output'],'N1*N2');self.assertFalse(r['neural_score_changed']);self.assertFalse(r['semantic_verified']);self.assertFalse(r['qualification_performed'])
    def test_rational_oracle(self):
        for a in range(-5,6):
            for b in range(1,10):
                for c in range(1,5):
                    result=verify_plan({'N1':str(a),'N2':str(b),'N3':str(c)},expression_plan('(N1+N2)/N3'))
                    self.assertEqual(Fraction(result['answer']),Fraction(a+b,c))
    def test_counterexample_not_proof(self):
        p=protocol('test','m','1','2','method');r=audit(p,[dict(id='a',source='s',group='g',unit='m',value='4',uncertainty='0',protocol_sha256=p['protocol_sha256'])]);self.assertEqual(r['status'],'counterexample_candidate');self.assertFalse(r['hypothesis_proven']);self.assertFalse(r['independence_verified'])
