import unittest
from super_professeur.sapiens_v7_pipeline import evaluate
from super_professeur.sapiens_v7_numeric_bridge import recover, expression_plan
from super_professeur.sapiens_v7_science import protocol,audit
from super_professeur.sapiens_v7_logic import verify_plan

class Regression(unittest.TestCase):
    def setUp(self):
        self.q='A pump delivers 12 ml/min for 5 minutes.'
        self.req={'rate':{'unit':'ml/min','domain':'positive'},'time':{'unit':'min','domain':'positive'}}
        self.ev=[dict(field='rate',value='12',unit='ml/min',source='source1'),dict(field='time',value='5',unit='min',source='source2')]
        self.mapping={'N1':'rate','N2':'time'}
    def run_case(self, raw='N1*N2', evidence=None, mapping=None, answer='60', **kw):
        return evaluate(self.q,raw,self.req,self.ev if evidence is None else evidence,self.mapping if mapping is None else mapping,lambda *_:dict(status='candidate',arithmetic_checked=True,answer=answer,quantities=[dict(id='N1',value='12',span=[16,18]),dict(id='N2',value='5',span=[30,31])]),**kw)
    def test_pipeline_success(self):
        r=self.run_case();self.assertEqual(r['answer'],'60');self.assertEqual(r['status'],'candidate')
        for key in ('semantic_verified','eligible_for_teaching_as_fact','neural_score_changed','training_performed','qualification_performed'):self.assertIs(r[key],False)
    def test_missing_stops_inspector(self):
        def fail(*_): self.fail('inspector called')
        self.assertEqual(evaluate(self.q,'N1*N2',self.req,self.ev[:1],self.mapping,fail)['reason'],'missing_evidence')
    def test_conflict(self):self.assertEqual(self.run_case(evidence=self.ev+[self.ev[0]|{'value':'13'}])['reason'],'conflicting_evidence')
    def test_mapping_duplicate(self): self.assertEqual(self.run_case(mapping={'N1':'rate','N2':'rate'})['reason'],'invalid_reviewed_mapping')
    def test_mapping_bad_reference(self):self.assertEqual(self.run_case(mapping={'N1':'rate','N99':'time'})['reason'],'quantity_mapping_mismatch')
    def test_disagreement(self):self.assertEqual(self.run_case(answer='61')['reason'],'arithmetic_crosscheck_failed')
    def test_malformed_tokens(self):
        for expr in ('N1 0*N2','N1**N2','N1//N2','N1N2+1','N1*(N2','N1+','N1+N2 N1','N1+N2+N1+N2+N1+N2+N1+N2+N1+N2'):
            with self.subTest(expr=expr):
                calls=[];r=recover(self.q,expr,lambda *a:calls.append(a));self.assertEqual(r['status'],'abstain');self.assertEqual(calls,[])
    def test_precedence(self): self.assertEqual(verify_plan({'N1':'2','N2':'3','N3':'4'},expression_plan('N1+N2*N3'))['answer'],'14')
    def test_parentheses(self):self.assertEqual(verify_plan({'N1':'2','N2':'3','N3':'4'},expression_plan('(N1+N2)*N3'))['answer'],'20')
    def test_associativity(self):self.assertEqual(verify_plan({'N1':'24','N2':'3','N3':'2'},expression_plan('N1/N2/N3'))['answer'],'4')
    def test_large_decimal_roundtrip(self):
        p=protocol('h','m','123456789012345678901234.123456789012345678901234','123456789012345678901235','method');self.assertEqual(audit(p,[])['status'],'insufficient_evidence')
    def test_science_does_not_certify_pipeline(self):
        p=protocol('h','ml','59','61','method');r=self.run_case();self.assertEqual(audit(p,[dict(id='a',source='s',group='g',unit='ml',value=r['answer'],uncertainty='0',protocol_sha256=p['protocol_sha256'])])['status'],'insufficient_evidence')
    def test_percent_locked(self):self.assertEqual(self.run_case(raw='N1*N2/100',answer='3/5')['reason'],'arithmetic_crosscheck_failed')
    def test_percent_explicit(self):self.assertEqual(self.run_case(raw='N1*N2/100',answer='3/5',allow_percent=True)['answer'],'3/5')
    def test_raw_score_unchanged(self):self.assertEqual(self.run_case()['raw_output'],'N1*N2')
if __name__=='__main__':unittest.main()
