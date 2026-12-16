import unittest
from super_professeur.sapiens_v7_uncertainty import assess

REQ={'sheets':{'unit':'count','domain':'nonnegative'}, 'time_per_sheet':{'unit':'min/count','domain':'positive'}}
def fact(field='sheets', value='21', unit='count', source='statement:1'):
    return dict(field=field,value=value,unit=unit,source=source)
A=fact(); B=fact('time_per_sheet','4','min/count','statement:2')
class GuardTests(unittest.TestCase):
    def check(self, evidence, reason, raw='100', req=REQ):
        r=assess(req,evidence,raw); self.assertEqual(r['reason'],reason)
        self.assertFalse(r['semantic_verified']);self.assertFalse(r['neural_score_changed']);self.assertFalse(r['eligible_for_teaching_as_fact']);self.assertIsNone(r['confidence']);return r
    def test_missing(self):
        r=self.check([A],'missing_evidence');self.assertEqual(r['candidate_output'],'UNKNOWN');self.assertEqual(r['raw_output'],'100');self.assertEqual(r['missing'],['time_per_sheet'])
    def test_empty(self): self.assertEqual(len(self.check([],'missing_evidence')['missing']),2)
    def test_complete(self): self.assertEqual(self.check([A,B],'schema_complete_review_required')['status'],'candidate')
    def test_model_unknown_complete(self): self.check([A,B],'model_abstained_despite_complete_schema','UNKNOWN')
    def test_model_unknown_missing(self): self.check([A],'missing_evidence','UNKNOWN')
    def test_conflict(self): self.assertEqual(self.check([A,fact(value='22'),B],'conflicting_evidence')['conflicts'],['sheets'])
    def test_conflict_missing(self): self.assertEqual(self.check([A,fact(value='22')],'conflicting_evidence')['missing'],['time_per_sheet'])
    def test_equivalent(self): self.check([A,fact(value='42/2'),B],'schema_complete_review_required')
    def test_sources(self): self.assertEqual(self.check([A,fact(source='statement:3'),B],'schema_complete_review_required')['facts']['sheets']['sources'],['statement:1','statement:3'])
    def test_unit(self): self.check([A,dict(B,unit='s/count')],'unit_mismatch')
    def test_zero_time(self): self.check([A,dict(B,value='0')],'domain_violation')
    def test_negative(self): self.check([dict(A,value='-1'),B],'domain_violation')
    def test_zero_count(self): self.check([dict(A,value='0'),B],'schema_complete_review_required')
    def test_fractional_count(self): self.check([dict(A,value='1/2'),B],'domain_violation')
    def test_nan(self): self.check([dict(A,value='NaN')],'invalid_evidence')
    def test_bad_fraction(self): self.check([dict(A,value='1/0')],'invalid_evidence')
    def test_unexpected_field(self): self.check([dict(A,field='other'),B],'invalid_evidence')
    def test_bad_source(self): self.check([dict(A,source='')],'invalid_evidence')
    def test_invalid_schema(self): self.check([A],'invalid_schema',req={'x':{'unit':[], 'domain':'any'}})
    def test_invalid_input(self): self.check([A]*65,'invalid_input')
    def test_invalid_raw(self): self.check([A],'invalid_model_output',raw='x'*1025)
    def test_empty_raw(self): self.check([A],'invalid_model_output',raw=' ')
    def test_wrong_type(self): self.check([dict(A,value=21)],'invalid_evidence')
    def test_missing_no_guessed_number(self): self.assertNotIn('answer',self.check([A],'missing_evidence'))
if __name__=='__main__':unittest.main()
