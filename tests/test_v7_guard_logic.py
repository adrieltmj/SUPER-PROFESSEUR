import unittest
from super_professeur.sapiens_v7_logic import verify_plan

def step(i,op,a,b):return {'id':f'S{i}','op':op,'args':[a,b]}
def plan(*s):return {'steps':list(s),'answer':f'S{len(s)}'}
class LogicTests(unittest.TestCase):
    def setUp(self):self.q={'N1':'12','N2':'5','N3':'3','N4':'99'}
    def test_stock(self):
        r=verify_plan(self.q,plan(step(1,'add','N1','N2'),step(2,'sub','S1','N3')))
        self.assertEqual(r['answer'],'14');self.assertEqual(r['unused_quantities'],['N4'])
    def test_exact_fraction(self):self.assertEqual(verify_plan(self.q,plan(step(1,'div','N2','N3')))['answer'],'5/3')
    def test_weighted(self):
        p=plan(step(1,'mul','N1','N2'),step(2,'mul','N3','N4'),step(3,'add','S1','S2'),step(4,'add','N1','N3'),step(5,'div','S3','S4'))
        self.assertEqual(verify_plan(self.q,p)['answer'],'119/5')
    def test_percentage(self):
        p=plan(step(1,'mul','N1','N2'),step(2,'div','S1','C100'))
        self.assertEqual(verify_plan(self.q,p,allow_percent=True)['answer'],'3/5')
        self.assertEqual(verify_plan(self.q,p)['status'],'abstain')
    def test_forward(self):self.assertEqual(verify_plan(self.q,plan(step(1,'add','S2','N1')))['status'],'abstain')
    def test_cycle(self):self.assertEqual(verify_plan(self.q,plan(step(1,'add','S1','N1')))['status'],'abstain')
    def test_unknown(self):self.assertEqual(verify_plan(self.q,plan(step(1,'add','N9','N1')))['status'],'abstain')
    def test_unconnected(self):self.assertEqual(verify_plan(self.q,plan(step(1,'add','N1','N2'),step(2,'sub','N1','N3')))['reason'],'unused_step')
    def test_zero(self):self.assertEqual(verify_plan(self.q,plan(step(1,'div','N1','C0')))['reason'],'division_by_zero')
    def test_constants(self):self.assertEqual(verify_plan(self.q,plan(step(1,'add','C0','C1')))['reason'],'no_grounded_quantity')
    def test_invalid_literal(self):self.assertEqual(verify_plan(self.q,plan(step(1,'add','N1','42')))['status'],'abstain')
    def test_invalid_op(self):self.assertEqual(verify_plan(self.q,plan(step(1,'eval','N1','N2')))['status'],'abstain')
    def test_invalid_value(self):self.assertEqual(verify_plan({'N1':'nan'},plan(step(1,'add','N1','C1')))['status'],'abstain')
    def test_budget(self):self.assertEqual(verify_plan(self.q,plan(*(step(i,'add','N1','N2') for i in range(1,10))))['reason'],'step_budget')
    def test_duplicate(self):self.assertEqual(verify_plan(self.q,plan(step(1,'add','N1','N2'),step(1,'add','S1','N3')))['status'],'abstain')
    def test_numeric_budget(self):
        p=plan(step(1,'mul','N1','N1'),step(2,'mul','S1','S1'))
        self.assertEqual(verify_plan({'N1':'9'*30},p)['reason'],'numeric_budget')
    def test_wrong_method_not_certified(self):
        r=verify_plan(self.q,plan(step(1,'div','N1','N2')))
        self.assertEqual(r['status'],'candidate');self.assertFalse(r['semantic_verified']);self.assertFalse(r['neural_score_changed']);self.assertFalse(r['eligible_for_teaching_as_fact'])
    def test_malformed(self):self.assertEqual(verify_plan(self.q,plan({'id':'S1','op':[],'args':['N1','N2']}))['status'],'abstain')
if __name__=='__main__':unittest.main()
