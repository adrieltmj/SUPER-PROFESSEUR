import unittest
from super_professeur.sapiens_v7_pipeline import evaluate

class ReceiptBoundaries(unittest.TestCase):
    def run_case(self, q, spans, vals, answer):
        fields = ['rate','time']
        req = {k: {'unit':'ratio','domain':'positive'} for k in fields}
        ev = [dict(field=k,value=v,unit='ratio',source=k) for k,v in zip(fields,vals)]
        receipt = [dict(id=f'N{i}',value=v,span=list(s)) for i,(s,v) in enumerate(zip(spans,vals),1)]
        def inspect(*_): return dict(status='candidate', arithmetic_checked=True, answer=answer, quantities=receipt)
        return evaluate(q,'N1*N2',req,ev,{'N1':'rate','N2':'time'},inspect)
    def test_partial_digits(self):
        self.assertEqual(self.run_case('12 and 5',[(0,1),(7,8)],['1','5'],'5')['reason'],'invalid_quantity_receipt')
    def test_partial_decimal(self):
        self.assertEqual(self.run_case('12.5 and 5',[(0,2),(9,10)],['12','5'],'60')['reason'],'invalid_quantity_receipt')
    def test_omitted_first(self):
        self.assertEqual(self.run_case('9, 12 and 5',[(3,5),(10,11)],['12','5'],'60')['reason'],'invalid_quantity_receipt')
    def test_omitted_last(self):
        self.assertEqual(self.run_case('12 and 5; code 99',[(0,2),(7,8)],['12','5'],'60')['reason'],'invalid_quantity_receipt')
    def test_embedded_identifier(self):
        self.assertEqual(self.run_case('A12 and 5',[(1,3),(8,9)],['12','5'],'60')['reason'],'invalid_quantity_receipt')
    def test_grouped_integer(self):
        self.assertEqual(self.run_case('1,200 and 5',[(0,5),(10,11)],['1200','5'],'6000')['answer'],'6000')
    def test_complete_decimal(self):
        self.assertEqual(self.run_case('12.5 and 2',[(0,4),(9,10)],['25/2','2'],'25')['answer'],'25')
    def test_native_grammar_ordinary(self):
        self.assertEqual(self.run_case('12 and 5',[(0,2),(7,8)],['12','5'],'60')['answer'],'60')
