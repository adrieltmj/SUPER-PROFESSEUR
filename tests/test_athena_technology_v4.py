"""Standard library regression tests; also discoverable by pytest."""
from fractions import Fraction as F
import json
import unittest

from tools import athena_technology_cases as cases
from tools import athena_technology_labs as labs
from tools.logos_code_execution_policy import sha


class TechnologyCaseTests(unittest.TestCase):
    def test_coverage(self):
        self.assertEqual(len(cases.coverage()['cases']), 4)
        self.assertEqual(set(cases.coverage()['disciplines']), set(labs.LABS))
        self.assertFalse(cases.coverage()['mastery_certified'])

    def test_invalid_inputs(self):
        for case in (None, [], 'missing', ''):
            with self.subTest(case=case):
                with self.assertRaises(ValueError):
                    cases.study(case, 2)
        for n in (True, 2.0, '2', None, -1, 1, 33, 10**50):
            with self.subTest(n=n):
                with self.assertRaises(ValueError):
                    cases.study('robot_sensor', n)

    def test_report_integrity(self):
        for case in cases.CASES:
            for n in range(2,33):
                with self.subTest(case=case,n=n):
                    r = cases.study(case,n)
                    self.assertEqual(r,cases.study(case,n))
                    self.assertEqual(r['sha256'],sha({k:v for k,v in r.items() if k!='sha256'}))
                    self.assertLess(len(json.dumps(r,allow_nan=False).encode()),65536)
                    self.assertLessEqual(len(r['rows']),35)
                    self.assertTrue(r['limitations'])
                    self.assertEqual(r['parameter'],n)
                    for key in ('physical_experiment','external_access','independent_reviewed','mastery_certified'):
                        self.assertIs(r[key],False)
                    for evidence in r['lab_evidence']:
                        self.assertEqual(evidence['sha256'],labs.run(evidence['subject'],n)['sha256'])
                    r['rows'].clear()
                    self.assertTrue(cases.study(case,n)['rows'])

    def test_edge_exhaustive(self):
        for n in range(2,33):
            with self.subTest(n=n):
                r=cases.study('edge_classification',n)
                valid=[]
                for t,row in enumerate(r['rows']):
                    tp=max(0,min(n,n+2-t))
                    fp=max(0,min(n,n-t))
                    volume=12*(tp+fp)
                    eligible=(volume<=12*n and 4*tp>=3*n)
                    self.assertEqual((row['threshold'],row['tp'],row['fp'],row['transmitted_bytes'],row['eligible']),
                                     (t,tp,fp,volume,eligible))
                    self.assertEqual(F(row['f1']),F(2*tp,n+tp+fp))
                    if eligible:
                        valid.append((F(2*tp,n+tp+fp),-volume,-t))
                if valid:
                    f1,negative_bytes,negative_threshold=max(valid)
                    self.assertTrue(r['result']['feasible'])
                    self.assertEqual(r['result']['selected_threshold'],-negative_threshold)
                    self.assertEqual(F(r['result']['selected_f1']),f1)
                    self.assertEqual(r['result']['selected_bytes'],-negative_bytes)
                    self.assertGreaterEqual(F(r['result']['selected_recall']),F(3,4))
                else:
                    self.assertFalse(r['result']['feasible'])
                    self.assertIsNone(r['result']['selected_threshold'])

    def test_robot_closed_form(self):
        for n in range(2,33):
            with self.subTest(n=n):
                r=cases.study('robot_sensor',n)
                alpha=F(2*n,2*n+1)
                self.assertEqual(F(r['assumptions']['measurement_attenuation']),alpha)
                for step,row in enumerate(r['rows']):
                    raw=(1-(1-alpha/2)**step)/alpha
                    ideal=1-F(1,2)**step
                    self.assertEqual(F(row['raw_position']),raw)
                    self.assertEqual(F(row['raw_measurement']),alpha*raw)
                    self.assertEqual(F(row['ideal_position']),ideal)
                    self.assertEqual(F(row['calibrated_position']),ideal)
                    self.assertEqual(F(row['raw_absolute_error']),abs(1-raw))
                    self.assertEqual(F(row['calibrated_absolute_error']),abs(1-ideal))
                self.assertTrue(r['result']['calibrated_matches_ideal'])
                self.assertEqual(F(r['result']['raw_equilibrium_position']),1/alpha)
                self.assertEqual(F(r['result']['calibrated_final_absolute_error']),F(1,2**n))
                self.assertEqual(r['result']['raw_final_absolute_error'],r['rows'][-1]['raw_absolute_error'])

    def test_telemetry_event_schedule(self):
        for n in range(2,33):
            with self.subTest(n=n):
                r=cases.study('telemetry_batching',n)
                options=[]
                for row in r['rows']:
                    b=row['capacity_samples']
                    groups=[list(range(i,min(i+b,n))) for i in range(0,n,b)]
                    volume=sum(len(g)+4 for g in groups)
                    wait=max(g[-1]-g[0] for g in groups)
                    self.assertEqual((row['frames'],row['bytes'],row['max_batch_wait_ms']), (len(groups),volume,wait))
                    self.assertEqual(row['partial_frame_samples'],n%b)
                    self.assertEqual(row['eligible'],wait<=3)
                    if wait<=3:
                        options.append((volume,b,wait))
                volume,b,wait=min(options)
                self.assertEqual((r['result']['selected_bytes'],r['result']['selected_capacity_samples'],
                                  r['result']['selected_max_batch_wait_ms']),(volume,b,wait))
                self.assertEqual(r['result']['saved_bytes'],5*n-volume)

    def test_audit_independent_count(self):
        for n in range(2,33):
            with self.subTest(n=n):
                r=cases.study('defensive_audit',n)
                allowed=sum(bool((i & (i//2)) & (1<<bit)) for i in range(n) for bit in range(3))
                denied=3*n-allowed
                full,partial=r['rows']
                self.assertEqual(full['records'],3*n)
                self.assertEqual(full['allowed_records'],allowed)
                self.assertEqual(partial['records'],denied)
                self.assertEqual(partial['allowed_records'],0)
                self.assertEqual(F(partial['decision_coverage']),F(denied,3*n))
                self.assertEqual(r['result']['hypothetical_missing_decisions'],allowed)
                self.assertEqual(r['result']['hypothetical_saved_bytes'],16*allowed)
                self.assertFalse(r['result']['production_policy_recommended'])

    def test_flat_import(self):
        from athena_technology_cases import study
        self.assertEqual(study('robot_sensor',2),cases.study('robot_sensor',2))


if __name__ == '__main__':
    unittest.main()
