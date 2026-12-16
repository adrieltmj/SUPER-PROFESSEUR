import copy
import unittest
from super_professeur.sapiens_v7_prometheus import protocol, audit, _digest


class Prometheus(unittest.TestCase):
    def setUp(self):
        self.p = protocol('Prediction under two conditions','fixed measurement method',[
            dict(id='low',unit='m',lower='9',upper='11'),
            dict(id='high',unit='m',lower='19',upper='21')])
        self.rows = [dict(id=f'r{i}',group=g,condition=c,unit='m',value=v,uncertainty='1',
                          source_sha256=f'{i+1:064x}',protocol_sha256=self.p['protocol_sha256'])
                     for i,(g,c,v) in enumerate([('a','low','10'),('a','high','20'),('b','low','10'),('b','high','20')])]
        self.commit = _digest(self.rows)

    def check(self, **overrides):
        args = dict(protocol_sha256=self.p['protocol_sha256'],evidence_sha256=_digest(self.rows))
        args.update(overrides)
        return audit(self.p,self.rows,**args)

    def test_compatible(self):
        old = copy.deepcopy((self.p,self.rows))
        r = self.check()
        self.assertEqual(r['status'],'compatible_declared_replications')
        self.assertEqual(r['compatible_groups'],['a','b'])
        self.assertEqual((self.p,self.rows),old)
        for k in ('source_authenticity_verified','independence_verified','preregistration_time_verified','hypothesis_proven','original_discovery','eligible_for_teaching_as_fact','training_performed','qualification_performed'):
            self.assertIs(r[k],False)

    def test_counterexample(self):
        self.rows[-1]['value']='30'
        self.assertEqual(self.check()['status'],'counterexample_candidate')

    def test_overlap(self):
        self.rows[-1]['value']='21'
        self.assertEqual(self.check()['status'],'inconclusive')

    def test_missing(self):
        self.rows.pop()
        r=self.check();self.assertEqual(r['status'],'insufficient_evidence');self.assertEqual(r['missing_conditions'],{'b':['high']})

    def test_empty(self):
        self.rows=[];self.assertEqual(self.check()['status'],'insufficient_evidence')

    def test_duplicate_source(self):
        self.rows[1]['source_sha256']=self.rows[0]['source_sha256']
        with self.assertRaises(ValueError):self.check()

    def test_duplicate_condition(self):
        self.rows[1]['condition']='low'
        with self.assertRaises(ValueError):self.check()

    def test_duplicate_id(self):
        self.rows[1]['id']=self.rows[0]['id']
        with self.assertRaises(ValueError):self.check()

    def test_unit(self):
        self.rows[0]['unit']='cm'
        with self.assertRaises(ValueError):self.check()

    def test_negative_uncertainty(self):
        self.rows[0]['uncertainty']='-1'
        with self.assertRaises(ValueError):self.check()

    def test_tampered_evidence(self):
        self.rows[0]['value']='9'
        with self.assertRaisesRegex(ValueError,'evidence commitment mismatch'):self.check(evidence_sha256=self.commit)

    def test_tampered_protocol(self):
        self.p['conditions'][0]['lower']='8'
        with self.assertRaisesRegex(ValueError,'protocol commitment mismatch'):self.check()

    def test_wrong_commitment(self):
        with self.assertRaises(ValueError):self.check(protocol_sha256='0'*64)

    def test_invalid_condition(self):
        self.rows[0]['condition']='unknown'
        with self.assertRaises(ValueError):self.check()

    def test_exact_fraction(self):
        self.rows[0]['value']='19/2';self.rows[0]['uncertainty']='1/2'
        self.assertEqual(self.check()['status'],'compatible_declared_replications')

    def test_incomplete_counterexample(self):
        self.rows.pop();self.rows[-1]['value']='100'
        self.assertEqual(self.check()['status'],'counterexample_candidate')
