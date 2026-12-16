"""Native arithmetic integration cases; reviewed mappings, no model inference."""
import unittest
from super_professeur.sapiens_v7_guard_integration import evaluate_reviewed

class NativeCases(unittest.TestCase):
    def run_reviewed(self, question, expr, values, *, percent=False):
        requirements = {f'q{i}': {'unit':'ratio','domain':'any'} for i in values}
        evidence = [dict(field=f'q{i}',value=v,unit='ratio',source=f'fixture:q{i}') for i,v in values.items()]
        return evaluate_reviewed(question, expr, requirements, evidence, {f'N{i}':f'q{i}' for i in values}, allow_percent=percent)
    def candidate(self, question, expr, values, expected, *, percent=False):
        r = self.run_reviewed(question, expr, values, percent=percent)
        self.assertEqual(r['status'],'candidate',r)
        self.assertEqual(r['answer'],expected)
        self.assertEqual(r['raw_output'],expr)
        self.assertFalse(r['semantic_verified'])
        self.assertFalse(r['eligible_for_teaching_as_fact'])
        self.assertFalse(r['neural_score_changed'])
    def test_inventory(self):
        self.candidate('Stock de 13, ajout de 5, retrait de 2.','N1+N2-N3',{1:'13',2:'5',3:'2'},'16')
    def test_flow_distractor_first(self):
        self.candidate('Serial 99. A pump delivers 12 ml/min for 5 minutes.','N2*N3',{2:'12',3:'5'},'60')
    def test_revenue_distractor_last(self):
        self.candidate('13 bowls at 5 credits each; fee 2 credits. Serial 99.','N1*N2-N3',{1:'13',2:'5',3:'2'},'63')
    def test_capacity(self):
        self.candidate('13 trays hold 5 books each; 2 already placed.','N1*N2-N3',{1:'13',2:'5',3:'2'},'63')
    def test_percentage(self):
        self.candidate('130 grams, 5 percent blue.','N1*N2/100',{1:'130',2:'5'},'13/2',percent=True)
    def test_weighted_mean(self):
        self.candidate('13 rolls of 5 grams and 2 rolls of 7 grams.','(N1*N2+N3*N4)/(N1+N3)',{1:'13',2:'5',3:'2',4:'7'},'79/15')
    def test_exact_decimal(self):
        self.candidate('12.5 units per min for 2 minutes.','N1*N2',{1:'25/2',2:'2'},'25')
    def test_negative_value(self):
        self.candidate('Temperature -4, increase of 7.','N1+N2',{1:'-4',2:'7'},'3')
    def test_grouped_value(self):
        self.candidate('1,200 items in 3 boxes.','N1/N2',{1:'1200',2:'3'},'400')
    def test_unapproved_percentage(self):
        self.assertEqual(self.run_reviewed('130 grams, 5 percent blue.','N1*N2/100',{1:'130',2:'5'})['status'],'abstain')
    def test_unreviewed_distractor_used(self):
        self.assertEqual(self.run_reviewed('Serial 99. Pump 12 ml/min for 5 minutes.','N1*N3',{2:'12',3:'5'})['status'],'abstain')
    def test_zero_divisor(self):
        self.assertEqual(self.run_reviewed('12 items, divisor 0.','N1/N2',{1:'12',2:'0'})['status'],'abstain')
    def test_unknown_output(self):
        req = {'time':{'unit':'min','domain':'positive'}}
        r = evaluate_reviewed('The pump runs.','UNKNOWN',req,[],{'N1':'time'})
        self.assertEqual(r['reason'],'missing_evidence')
        self.assertEqual(r['raw_output'],'UNKNOWN')
        self.assertFalse(r['neural_score_changed'])
