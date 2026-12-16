import unittest
from super_professeur.sapiens_v7_science import protocol, audit

class TestScience(unittest.TestCase):
    def setUp(self):
        self.p = protocol('A volume is between 9 and 11 mL','mL','9','11','calibrated measurement')
    def row(self, i=1, **kw):
        return dict(id=str(i),source=f'lab-report-{i}',group=f'lab-{i}',unit='mL',value='10',uncertainty='1',protocol_sha256=self.p['protocol_sha256']) | kw
    def test_empty(self): self.assertEqual(audit(self.p,[])['status'],'insufficient_evidence')
    def test_one(self): self.assertEqual(audit(self.p,[self.row()])['status'],'insufficient_evidence')
    def test_two(self): self.assertEqual(audit(self.p,[self.row(),self.row(2)])['status'],'compatible_declared_replications')
    def test_same_group(self): self.assertEqual(audit(self.p,[self.row(),self.row(2,group='lab-1')])['compatible_declared_groups'],1)
    def test_counterexample_high(self): self.assertEqual(audit(self.p,[self.row(value='13')])['status'],'counterexample_candidate')
    def test_counterexample_low(self): self.assertEqual(audit(self.p,[self.row(value='7')])['status'],'counterexample_candidate')
    def test_overlap(self): self.assertEqual(audit(self.p,[self.row(value='11')])['status'],'inconclusive')
    def test_touch_boundary(self): self.assertEqual(audit(self.p,[self.row(value='12')])['status'],'inconclusive')
    def test_counterexample_priority(self): self.assertEqual(audit(self.p,[self.row(),self.row(2),self.row(3,value='20')])['status'],'counterexample_candidate')
    def test_inconclusive_priority(self): self.assertEqual(audit(self.p,[self.row(),self.row(2),self.row(3,value='11')])['status'],'inconclusive')
    def test_fraction(self): self.assertEqual(audit(self.p,[self.row(value='19/2',uncertainty='1/2')])['trace'][0]['interval'],['9','10'])
    def test_tamper(self):
        with self.assertRaises(ValueError): audit(self.p|{'upper':'12'},[])
    def test_wrong_protocol(self):
        with self.assertRaises(ValueError): audit(self.p,[self.row(protocol_sha256='wrong')])
    def test_wrong_unit(self):
        with self.assertRaises(ValueError): audit(self.p,[self.row(unit='L')])
    def test_duplicate_id(self):
        with self.assertRaises(ValueError): audit(self.p,[self.row(),self.row(2,id='1')])
    def test_duplicate_source(self):
        with self.assertRaises(ValueError): audit(self.p,[self.row(),self.row(2,source='lab-report-1')])
    def test_negative_uncertainty(self):
        with self.assertRaises(ValueError): audit(self.p,[self.row(uncertainty='-1')])
    def test_zero_denominator(self):
        with self.assertRaises(ValueError): audit(self.p,[self.row(value='1/0')])
    def test_float(self):
        with self.assertRaises(ValueError): audit(self.p,[self.row(value=10.0)])
    def test_expression(self):
        with self.assertRaises(ValueError): audit(self.p,[self.row(value='5+5')])
    def test_bad_interval(self):
        with self.assertRaises(ValueError): protocol('h','m','2','1','method')
    def test_bad_minimum(self):
        with self.assertRaises(ValueError): protocol('h','m','1','2','method',True)
    def test_missing_source(self):
        with self.assertRaises(ValueError): audit(self.p,[self.row(source=' ')])
    def test_no_proof(self):
        r=audit(self.p,[self.row(),self.row(2)])
        for k in ('hypothesis_proven','independence_verified','source_authenticity_verified','preregistration_time_verified','training_performed','qualification_performed'): self.assertIs(r[k],False)
    def test_determinism(self): self.assertEqual(audit(self.p,[self.row()]),audit(self.p,[self.row()]))

if __name__=='__main__': unittest.main()
