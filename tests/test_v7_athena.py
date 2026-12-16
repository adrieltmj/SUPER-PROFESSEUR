import unittest
from super_professeur.sapiens_v7_athena import guided, _exercise, FAMILIES

class Athena(unittest.TestCase):
    def test_all_arithmetic(self):
        for family in FAMILIES:
            for seed in (0,1,17,999):
                for phase in range(3):
                    with self.subTest(family=family,seed=seed,phase=phase):
                        self.assertTrue(_exercise(family,seed,phase)['answer'])
    def test_no_answer_leak(self):
        r=guided('flow',0,[])
        self.assertNotIn('answer',r);self.assertIsNone(r['revealed_solution'])
    def test_transfer(self):
        ev=[dict(action='attempt',answer=_exercise('flow',0,p)['answer']) for p in range(3)]
        r=guided('flow',0,ev);self.assertTrue(r['transfer_signal']);self.assertFalse(r['mastery_certified']);self.assertEqual(r['phase'],'complete')
    def test_hint(self):
        r=guided('flow',0,[dict(action='hint'),dict(action='attempt',answer='303')]);self.assertEqual(r['outcomes'][0]['result'],'correct_after_support_or_retry')
    def test_wrong(self):
        r=guided('flow',0,[dict(action='attempt',answer='0')]);self.assertEqual(r['phase'],'diagnostic');self.assertEqual(r['attempts_current'],1)
    def test_retry(self):
        r=guided('flow',0,[dict(action='attempt',answer='0'),dict(action='attempt',answer='303')]);self.assertEqual(r['outcomes'][0]['result'],'correct_after_support_or_retry')
    def test_reveal(self):
        r=guided('flow',0,[dict(action='reveal')]);self.assertEqual(r['phase'],'practice');self.assertIn('303',r['revealed_solution'])
    def test_unknown(self):
        r=guided('uncertainty',0,[dict(action='attempt',answer='UNKNOWN')]);self.assertEqual(r['phase'],'practice')
    def test_unknown_not_always(self):
        r=guided('uncertainty',0,[dict(action='attempt',answer='UNKNOWN')]*2);self.assertEqual(r['phase'],'practice');self.assertEqual(r['attempts_current'],1)
    def test_distinct(self):
        for f in FAMILIES:
            self.assertEqual(len({_exercise(f,0,p)['question'] for p in range(3)}),3)
    def test_assisted_transfer(self):
        r=guided('flow',0,[dict(action='reveal')]*2+[dict(action='hint'),dict(action='attempt',answer=_exercise('flow',0,2)['answer'])]);self.assertFalse(r['transfer_signal'])
    def test_finished(self):
        with self.assertRaises(ValueError):guided('flow',0,[dict(action='reveal')]*4)
    def test_invalid(self):
        for args in [('bad',0,[]),('flow',True,[]),('flow',1000,[]),('flow',0,[dict(action='hint')]*2),('flow',0,[dict(action='hint',answer='3')]),('flow',0,[dict(action='attempt',answer='')]),('flow',0,[dict(action='hint')]*25)]:
            with self.assertRaises(ValueError):guided(*args)
    def test_fraction(self):
        r=guided('percentage',0,[dict(action='attempt',answer='3.03')]);self.assertEqual(r['phase'],'practice')
    def test_no_model(self):
        r=guided('flow',0,[]);self.assertEqual(r['model_calls'],0);self.assertFalse(r['neural_alignment_validated'])
