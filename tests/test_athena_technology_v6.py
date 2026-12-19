"""Local SQLite persistence, versioned replay, and review recommendation tests."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import json
import sqlite3
import tempfile
import threading
import unittest

from tools import athena_technology_progress as progress
from tools import athena_technology_teaching as teaching
from tools.logos_code_execution_policy import canonical

EXPECTED = {
    'computing':('160','17','15','Ajouter un test ciblé','11','Utiliser les mêmes entrées'),
    'ai':('Classification de textes','4/5','4/5','3/4','1024','Un lot final distinct'),
    'robotics':('60','30','10','-15','Passer à un état de repli et réévaluer','Répéter les mêmes perturbations et conserver les échecs'),
    'electronics':('Il est nul','4','9','256','60','20'),
    'telecommunications':('60','6','50','4/5','4','Contrôler la charge et répéter les mesures'),
    'cybersecurity':('La propagation liée à la réutilisation du secret','Écriture','Refus de lecture','7/10','Aucun droit','S’arrêter et obtenir une autorisation explicite avant extension'),
}

KEY=b'A'*32
OTHER=b'B'*32
PROFILE='local_learner'


def action(store,state,act,response=None,unit=None):
    return store.act(state['profile'],state['session_id'],state['revision'],act,
                     state['question']['id'],response,unit)


def correct_practice(store,state,seed):
    p=teaching.exercise(state['target'],(seed+state['level']-1)%2**32)
    example=p['options'][0] if p['options'] else '0'
    answer=teaching.grade(state['target'],(seed+state['level']-1)%2**32,p['id'],example,p['unit'])['answer']
    return action(store,state,'attempt',answer,p['unit'])


def without_feedback(v):
    return {k:value for k,value in v.items() if k!='feedback'}


class Clock:
    def __init__(self):
        self.now=1000000
    def __call__(self):
        return self.now


class ProgressTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'progress.sqlite3'
        self.clock=Clock()
        self.store=progress.TechnologyProgressStore(self.path,KEY,clock=self.clock)

    def reopen(self):
        return progress.TechnologyProgressStore(self.path,KEY,clock=self.clock)

    def test_full_paths_reopen_every_event(self):
        for discipline,answers in EXPECTED.items():
            for seed in (0,2,2**32-1):
                with self.subTest(discipline=discipline,seed=seed):
                    state=self.store.start(PROFILE,discipline,seed=seed)
                    ident=state['session_id']
                    for level,answer in enumerate(answers,1):
                        self.assertEqual(state['level'],level)
                        self.clock.now+=1
                        state=correct_practice(self.reopen(),state,seed)
                        self.assertEqual(without_feedback(state),self.reopen().resume(PROFILE,ident))
                        self.clock.now+=1
                        state=action(self.reopen(),state,'attempt',answer,state['question']['unit'])
                        self.assertEqual(without_feedback(state),self.reopen().resume(PROFILE,ident))
                        self.assertEqual(state['revision'],level*2)
                        self.assertEqual(len(state['review_recommendations']),level)
                    self.assertEqual(state['phase'],'complete')
                    self.assertEqual(state['levels_with_progression_evidence'],6)
                    self.assertTrue(all(x['reason']=='refresh_after_progress' for x in state['review_recommendations']))
                    self.assertFalse(state['retention_verified'])
                    self.assertFalse(state['mastery_certified'])

    def test_due_after_success_and_failed_transfer(self):
        state=self.store.start(PROFILE,'computing',1,2)
        state=correct_practice(self.store,state,2)
        state=action(self.store,state,'attempt','160','bits')
        first=state['review_recommendations'][0]
        self.assertEqual(first['due_at'],self.clock.now+progress.DAY)
        self.assertFalse(first['due'])
        self.clock.now+=progress.DAY-1
        self.assertFalse(self.store.resume(PROFILE,state['session_id'])['review_recommendations'][0]['due'])
        self.clock.now+=1
        self.assertTrue(self.store.resume(PROFILE,state['session_id'])['review_recommendations'][0]['due'])
        state=correct_practice(self.store,state,2)
        state=action(self.store,state,'skip')
        self.assertEqual(state['phase'],'complete')
        self.assertEqual(state['recommended_target'],'computing:2')
        target=next(r for r in state['review_recommendations'] if r['target']=='computing:2')
        self.assertEqual(target['reason'],'review_needed')
        self.assertEqual(target['due_at'],self.clock.now)
        self.assertTrue(target['due'])

    def test_assistance_and_invalid_actions_are_replayed(self):
        s=self.store.start(PROFILE,'electronics',2,7)
        s=action(self.store,s,'hint')
        self.assertEqual(s['hints'],1)
        self.assertEqual(without_feedback(s),self.reopen().resume(PROFILE,s['session_id']))
        for act,response,unit in [('hint',None,None),('attempt','1/0','V'),('unknown',None,None)]:
            before=self.reopen().resume(PROFILE,s['session_id'])
            with self.assertRaises(ValueError):
                action(self.store,s,act,response,unit)
            self.assertEqual(self.reopen().resume(PROFILE,s['session_id']),before)
        s=action(self.store,s,'attempt','0','wrong')
        s=correct_practice(self.reopen(),s,7)
        s=action(self.store,s,'hint')
        s=action(self.reopen(),s,'attempt','4','A')
        self.assertEqual(s['phase'],'complete')
        rec=s['history']['electronics:2']
        self.assertEqual(rec['practice']['outcome'],'correct_after_support_or_retry')
        self.assertEqual(rec['transfer']['outcome'],'correct_after_support_or_retry')
        self.assertFalse(rec['advance_allowed'])
        self.assertEqual(without_feedback(s),self.reopen().resume(PROFILE,s['session_id']))

    def test_stale_revision_and_concurrent_action(self):
        s=self.store.start(PROFILE,'ai')
        barrier=threading.Barrier(2)
        def run():
            local=self.reopen()
            barrier.wait(timeout=5)
            try:
                action(local,s,'hint')
                return 'ok'
            except ValueError as e:
                return str(e)
        with ThreadPoolExecutor(max_workers=2) as pool:
            tasks=[pool.submit(run) for _ in range(2)]
            self.assertCountEqual([t.result(timeout=10) for t in tasks],['ok','stale revision'])
        current=self.store.resume(PROFILE,s['session_id'])
        self.assertEqual((current['revision'],current['hints']),(1,1))
        with self.assertRaises(ValueError):
            action(self.store,s,'skip')

    def test_profile_isolation_and_pagination(self):
        first=self.store.start(PROFILE,'ai')
        self.clock.now+=1
        second=self.store.start(PROFILE,'computing')
        other=self.store.start('other_local','ai')
        with self.assertRaises(ValueError):
            self.store.resume('other_local',first['session_id'])
        with self.assertRaises(ValueError):
            self.store.act('other_local',first['session_id'],0,'skip',first['question']['id'])
        page=self.store.list_sessions(PROFILE,limit=1)
        self.assertEqual(page['sessions'][0]['session_id'],second['session_id'])
        self.assertEqual(page['next_offset'],1)
        page2=self.store.list_sessions(PROFILE,limit=1,offset=1)
        self.assertEqual(page2['sessions'][0]['session_id'],first['session_id'])
        self.assertIsNone(page2['next_offset'])
        self.assertNotIn('question',page2['sessions'][0])
        self.assertEqual(self.store.list_sessions('other_local')['sessions'][0]['session_id'],other['session_id'])
        self.assertEqual(self.store.list_sessions('empty')['sessions'],[])

    def test_tampering_and_wrong_key(self):
        for corruption in ('payload','tag','unicode_tag','oversize','profile','updated_at','id'):
            with self.subTest(corruption=corruption):
                s=self.store.start(PROFILE,'ai')
                ident=s['session_id']
                wrong=progress.TechnologyProgressStore(self.path,OTHER,clock=self.clock)
                with self.assertRaises(ValueError):
                    wrong.resume(PROFILE,ident)
                with closing(sqlite3.connect(self.path)) as db, db:
                    column={'unicode_tag':'tag','oversize':'payload'}.get(corruption,corruption)
                    value={'payload':b'{}','tag':'0'*64,'unicode_tag':'é'*64,'oversize':b'x'*(progress.MAX_PAYLOAD+1),'profile':'other_local',
                           'updated_at':self.clock.now+1,'id':'f'*32}[corruption]
                    db.execute(f'UPDATE {progress.TABLE} SET {column}=? WHERE id=?',(value,ident))
                with self.assertRaises(ValueError):
                    self.store.resume('other_local' if corruption=='profile' else PROFILE,
                                      'f'*32 if corruption=='id' else ident)

    def test_authenticated_but_inconsistent_state_rejected(self):
        s=self.store.start(PROFILE,'robotics')
        with closing(sqlite3.connect(self.path)) as db,db:
            raw=db.execute(f'SELECT payload FROM {progress.TABLE} WHERE id=?',(s['session_id'],)).fetchone()[0]
            payload=json.loads(raw)
            payload['state_sha']='0'*64
            raw=canonical(payload)
            db.execute(f'UPDATE {progress.TABLE} SET payload=?,tag=? WHERE id=?',
                       (raw,self.store._tag(raw),s['session_id']))
        with self.assertRaisesRegex(ValueError,'does not match replay'):
            self.store.resume(PROFILE,s['session_id'])

    def test_existing_science_tables_preserved(self):
        with closing(sqlite3.connect(self.path)) as db,db:
            for table in ('sessions','reviews'):
                db.execute(f'CREATE TABLE {table} (id TEXT PRIMARY KEY,payload BLOB,tag TEXT)')
                db.execute(f'INSERT INTO {table} VALUES (?,?,?)',('old',b'science','original'))
        state=self.reopen().start(PROFILE,'ai')
        action(self.store,state,'skip')
        with closing(sqlite3.connect(self.path)) as db:
            for table in ('sessions','reviews'):
                self.assertEqual(db.execute(f'SELECT * FROM {table}').fetchall(),[('old',b'science','original')])

    def test_clock_and_bounds(self):
        s=self.store.start(PROFILE,'ai')
        self.clock.now-=1
        with self.assertRaisesRegex(ValueError,'backwards'):
            self.store.resume(PROFILE,s['session_id'])
        with self.assertRaisesRegex(ValueError,'backwards'):
            action(self.store,s,'skip')
        for invalid in (True,-1,2**63,1.0):
            with self.subTest(clock=invalid):
                self.clock.now=invalid
                with self.assertRaises(ValueError):
                    self.store.start(PROFILE,'ai')
        self.clock.now=1000000
        self.assertEqual(self.store.resume(PROFILE,s['session_id'])['revision'],0)
        for invalid in (True,-1,48,'0'):
            with self.subTest(revision=invalid):
                with self.assertRaises(ValueError):
                    self.store.act(PROFILE,s['session_id'],invalid,'skip',s['question']['id'])
        for profile in ('','a/b',' '*8,'x'*65,None):
            with self.subTest(profile=profile):
                with self.assertRaises(ValueError):
                    self.store.list_sessions(profile)
        for kwargs in ({'limit':0},{'limit':51},{'offset':-1},{'offset':100001},{'limit':True}):
            with self.subTest(pagination=kwargs):
                with self.assertRaises(ValueError):
                    self.store.list_sessions(PROFILE,**kwargs)

    def test_constructor_and_flat_import(self):
        for path,key in ((':memory:',KEY),('',KEY),(self.path,b'short'),(self.path,'A'*32)):
            with self.subTest(path=str(path),key=type(key)):
                with self.assertRaises(ValueError):
                    progress.TechnologyProgressStore(path,key)
        from athena_technology_progress import TechnologyProgressStore
        state=self.store.start(PROFILE,'ai')
        self.assertEqual(TechnologyProgressStore(self.path,KEY,clock=self.clock).resume(PROFILE,state['session_id']),state)


if __name__=='__main__':
    unittest.main()
