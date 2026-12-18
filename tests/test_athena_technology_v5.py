from copy import deepcopy
import unittest

from tools import athena_technology_teaching as teaching
from tools import athena_technology_tutor as tutor


# Known reference answers for independently checking the fixed new exercises.
EXPECTED = {
    'computing':('160','17','15','Ajouter un test ciblé','11','Utiliser les mêmes entrées'),
    'ai':('Classification de textes','4/5','4/5','3/4','1024','Un lot final distinct'),
    'robotics':('60','30','10','-15','Passer à un état de repli et réévaluer','Répéter les mêmes perturbations et conserver les échecs'),
    'electronics':('Il est nul','4','9','256','60','20'),
    'telecommunications':('60','6','50','4/5','4','Contrôler la charge et répéter les mesures'),
    'cybersecurity':('La propagation liée à la réutilisation du secret','Écriture','Refus de lecture','7/10','Aucun droit','S’arrêter et obtenir une autorisation explicite avant extension'),
}


def practice_answer(session, seed):
    s=session.status()
    p=teaching.exercise(s['target'],(seed+s['level']-1)%2**32)
    sample=p['options'][0] if p['options'] else '0'
    return teaching.grade(s['target'],(seed+s['level']-1)%2**32,p['id'],sample,p['unit'])['answer']


def answer(session, value):
    p=session.status()['question']
    return session.act('attempt',p['id'],value,p['unit'])


def wrong(session):
    p=session.status()['question']
    # Use unit mismatch to guarantee rejection without depending on the answer.
    return session.act('attempt',p['id'],p['options'][0] if p['options'] else '0','wrong-unit')


class TechnologyTutorTests(unittest.TestCase):
    def test_coverage(self):
        self.assertEqual(tutor.coverage()['practice_targets'],teaching.coverage()['targets_with_example'])
        self.assertEqual(len(tutor.coverage()['transfer_targets']),36)

    def test_full_paths(self):
        for discipline,values in EXPECTED.items():
            for seed in (0,2,2**32-1):
                with self.subTest(discipline=discipline,seed=seed):
                    t=tutor.TechnologyTutor(discipline,1,seed)
                    for level,expected in enumerate(values,1):
                        first=t.status()['question']
                        self.assertNotIn('answer',first)
                        self.assertEqual(t.status()['level'],level)
                        self.assertEqual(t.status()['phase'],'practice')
                        next_state=answer(t,practice_answer(t,seed))
                        self.assertEqual(next_state['phase'],'transfer')
                        transfer=next_state['question']
                        self.assertNotEqual(first['id'],transfer['id'])
                        self.assertNotEqual(first['question'],transfer['question'])
                        self.assertNotIn('answer',transfer)
                        with self.assertRaises(ValueError):
                            t.act('skip',first['id'])
                        after=answer(t,expected)
                        record=after['history'][f'{discipline}:{level}']
                        self.assertEqual(record['practice']['outcome'],'unassisted_first_attempt')
                        self.assertEqual(record['transfer']['outcome'],'unassisted_first_attempt')
                        self.assertTrue(record['advance_allowed'])
                        self.assertEqual(after['levels_with_progression_evidence'],level)
                        self.assertFalse(after['mastery_certified'])
                        self.assertFalse(after['independent_assessment'])
                    self.assertEqual(t.status()['phase'],'complete')
                    self.assertIsNone(t.status()['recommended_target'])
                    self.assertIsNone(t.status()['question'])

    def test_each_start_level_and_assisted_practice(self):
        for discipline,values in EXPECTED.items():
            for level,expected in enumerate(values,1):
                with self.subTest(discipline=discipline,level=level):
                    seed=7
                    t=tutor.TechnologyTutor(discipline,level,seed)
                    p=t.status()['question']
                    t.act('hint',p['id'])
                    with self.assertRaises(ValueError):
                        t.act('hint',p['id'])
                    wrong(t)
                    answer(t,practice_answer(t,seed))
                    after=answer(t,expected)
                    row=after['history'][f'{discipline}:{level}']
                    self.assertEqual(row['practice'],{'outcome':'correct_after_support_or_retry','attempts':2,'hints':1})
                    self.assertTrue(row['advance_allowed'])
                    self.assertEqual(after['phase'],'practice' if level<6 else 'complete')

    def test_transfer_support_blocks_advance(self):
        for action in ('hint','wrong','skip','three_wrong'):
            with self.subTest(action=action):
                t=tutor.TechnologyTutor('computing',1,0)
                answer(t,practice_answer(t,0))
                p=t.status()['question']
                if action=='hint':
                    t.act('hint',p['id'])
                    answer(t,'160')
                elif action=='wrong':
                    wrong(t)
                    answer(t,'160')
                elif action=='skip':
                    t.act('skip',p['id'])
                else:
                    for _ in range(3):
                        wrong(t)
                s=t.status()
                self.assertEqual(s['phase'],'complete')
                self.assertEqual(s['recommended_target'],'computing:1')
                self.assertFalse(s['history']['computing:1']['advance_allowed'])
                self.assertEqual(s['levels_with_progression_evidence'],0)
                with self.assertRaises(ValueError):
                    t.act('skip',p['id'])

    def test_practice_failure_or_skip_blocks_advance(self):
        for action in ('skip','fail'):
            with self.subTest(action=action):
                t=tutor.TechnologyTutor('robotics',4,1)
                if action=='skip':
                    t.act('skip',t.status()['question']['id'])
                else:
                    for _ in range(3):
                        wrong(t)
                answer(t,'-15')
                self.assertEqual(t.status()['recommended_target'],'robotics:4')
                self.assertFalse(t.status()['history']['robotics:4']['advance_allowed'])

    def test_invalid_action_does_not_mutate(self):
        t=tutor.TechnologyTutor('computing')
        before=deepcopy(t.status())
        p=before['question']
        for args in [('skip','stale'),('unknown',p['id']),('hint',p['id'],'0'),
                     ('attempt',p['id'],'1/0',p['unit']),('attempt',p['id'],'0',None),
                     ('attempt',p['id'],'9'*100,p['unit']),('attempt',p['id'],' '*200+'1',p['unit']),('attempt',p['id'],None,p['unit'])]:
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    t.act(*args)
                self.assertEqual(t.status(),before)
        before['question']['options'].append('fake')
        self.assertNotIn('fake',t.status()['question']['options'])

    def test_invalid_init(self):
        for args in [(None,),('physics',),([],),('ai',True),('ai',0),('ai',7),
                     ('ai',1,True),('ai',1,-1),('ai',1,2**32),('ai',1,'0')]:
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    tutor.TechnologyTutor(*args)

    def test_exact_numeric_and_option_validation(self):
        t=tutor.TechnologyTutor('ai',2,0)
        answer(t,practice_answer(t,0))
        self.assertEqual(answer(t,'0,8')['level'],3)
        c=tutor.TechnologyTutor('ai',1,0)
        answer(c,practice_answer(c,0))
        p=c.status()['question']
        with self.assertRaises(ValueError):
            c.act('attempt',p['id'],'not an option','')
        self.assertEqual(c.status()['attempts'],0)

    def test_flat_import(self):
        from athena_technology_tutor import TechnologyTutor
        self.assertEqual(TechnologyTutor('ai',1,0).status(),tutor.TechnologyTutor('ai',1,0).status())


if __name__=='__main__':
    unittest.main()
