"""V7 question bank, exact scheduling, encrypted review and checkpoint tests."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from fractions import Fraction as F
from pathlib import Path
import os
import shutil
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import patch

try:
    import cryptography
except ImportError:
    raise unittest.SkipTest('optional requirements-athena-protected.txt not installed')
if os.name!='posix':
    raise unittest.SkipTest('protected backend currently requires POSIX')

from tools import athena_technology_review_questions as q
from tools import athena_technology_retention as retention
from tools import athena_technology_teaching as teaching
from tools import athena_technology_tutor as tutor

DAY=retention.DAY
KEY=b'D'*32
PROFILE='learner_local'
SCOPE='a'*32


class QuestionTests(unittest.TestCase):
    def test_all_180_questions(self):
        coverage=q.coverage()
        self.assertEqual(coverage['total_templates'],180)
        self.assertEqual(coverage['targets'],teaching.coverage()['targets_with_example'])
        for target in coverage['targets']:
            seen={tutor.TRANSFER[target][0],teaching.exercise(target,2)['question']}
            for i in range(5):
                with self.subTest(target=target,index=i):
                    p=q.exercise(target,i,SCOPE)
                    self.assertEqual(p,q.exercise(target,i,SCOPE))
                    self.assertNotIn(p['question'],seen)
                    seen.add(p['question'])
                    self.assertNotIn('answer',p)
                    self.assertNotEqual(p['id'],q.exercise(target,i,'b'*32)['id'])
                    if p['options']:
                        # Checks answer-routing and distractors, not independent domain review.
                        answer=q.CONCEPTS[target][i][1]
                        self.assertEqual(len(set(p['options'])),3)
                        self.assertTrue(q.grade(target,i,SCOPE,p['id'],answer,p['unit']))
                        for choice in p['options']:
                            if choice!=answer:
                                self.assertFalse(q.grade(target,i,SCOPE,p['id'],choice,p['unit']))

    def test_numeric_answers_by_reference(self):
        for i in range(5):
            a=23+3*i;b=3+i;c=2+i
            expected={
                'computing:1':8*a,'computing:2':a,'computing:3':(1<<b)-1,'computing:5':a+1,
                'ai:2':F(a,a+b),'ai:3':F(a,a+b),'ai:4':F(a,1)/(a+F(b+c,2)),'ai:5':a*a*b,
                'robotics:1':F(b,3),'robotics:2':F(a*b,2),'robotics:3':F(a+b,2),'robotics:4':-a*b,
                'electronics:2':F(a,b),'electronics:3':F(a,1)/(1+F(b,c)),
                'electronics:4':1<<b,'electronics:5':a*b,'electronics:6':a+b,
                'telecommunications:1':a*b,'telecommunications:2':F(a,b),
                'telecommunications:3':a+a,'telecommunications:4':F(a,a+b),
                'telecommunications:5':F(1,b)**2,'cybersecurity:4':F(a,a+b)}
            self.assertEqual(set(expected),set(q.CALCULATIONS))
            for target,value in expected.items():
                with self.subTest(target=target,index=i):
                    p=q.exercise(target,i,SCOPE)
                    self.assertTrue(q.grade(target,i,SCOPE,p['id'],str(value),p['unit']))
                    self.assertFalse(q.grade(target,i,SCOPE,p['id'],str(value),'wrong'))
                    self.assertFalse(q.grade(target,i,SCOPE,p['id'],str(F(value)+1),p['unit']))

    def test_question_input_bounds(self):
        for target,i,scope in (('unknown',0,SCOPE),('ai:1',True,SCOPE),('ai:1',5,SCOPE),
                               ('ai:1',-1,SCOPE),('ai:1',0,'invalid')):
            with self.subTest(target=target,index=i,scope=scope):
                with self.assertRaises(ValueError):
                    q.exercise(target,i,scope)
        p=q.exercise('computing:1',0,SCOPE)
        for response in ('1/0','1e9','9'*100,' '*200+'1',None):
            with self.subTest(response=response):
                with self.assertRaises(ValueError):
                    q.grade('computing:1',0,SCOPE,p['id'],response,'bits')
        with self.assertRaises(ValueError):
            q.grade('computing:1',0,SCOPE,'stale','184','bits')


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.directory=self.root/'private'
        self.now=100000
        self.store=self.reopen()

    def reopen(self):
        return retention.TechnologyRetentionStore(self.directory,KEY,clock=lambda:self.now)

    def origin(self,success=True):
        p=self.store.start(PROFILE,'computing',seed=2)
        p=self.store.act(PROFILE,p['session_id'],p['revision'],'attempt',p['question']['id'],'16','bits',checkpoint=p['checkpoint'])
        p=self.store.act(PROFILE,p['session_id'],p['revision'],'attempt' if success else 'skip',p['question']['id'],
                         '160' if success else None,'bits' if success else None,checkpoint=p['checkpoint'])
        return p

    def enroll(self,origin):
        return self.store.enroll_review(PROFILE,origin['session_id'],'computing:1',origin_checkpoint=origin['checkpoint'])

    def status(self,origin,review,store=None):
        return (store or self.reopen()).review_status(PROFILE,review['review_id'],
            checkpoint=review['checkpoint'],origin_checkpoint=origin['checkpoint'])

    def submit(self,origin,review,response,unit='bits',store=None):
        return (store or self.reopen()).submit_review(PROFILE,review['review_id'],review['revision'],
            review['question']['id'],response,unit,checkpoint=review['checkpoint'],origin_checkpoint=origin['checkpoint'])

    def test_all_intervals_55_days_and_restart(self):
        origin=self.origin()
        r=self.enroll(origin)
        created=self.now
        seen=set()
        for i,days in enumerate((1,3,7,14,30)):
            self.assertEqual(r['due_at'],self.now+days*DAY)
            self.now+=days*DAY-1
            self.assertFalse(self.status(origin,r)['due'])
            self.now+=1
            r=self.status(origin,r)
            self.assertTrue(r['due'])
            self.assertNotIn(r['question']['question'],seen)
            seen.add(r['question']['question'])
            r=self.submit(origin,r,str(8*(23+3*i)))
            self.assertTrue(r['passed'])
            self.assertEqual(r['delayed_correct_count'],i+1)
            self.assertEqual(r['history'][-1]['delay_seconds'],days*DAY)
            self.assertEqual(self.status(origin,r),{k:v for k,v in r.items() if k!='passed'})
        self.assertEqual(self.now-created,55*DAY)
        self.assertTrue(r['exhausted'])
        self.assertIsNone(r['due_at'])
        self.assertIsNone(r['question'])
        self.assertFalse(r['retention_certified'])

    def test_all_targets_persist_five_reviews(self):
        for target in q.coverage()['targets']:
            discipline,level=target.split(':')
            with self.subTest(target=target):
                seed=0
                state=self.store.start(PROFILE,discipline,int(level),seed)
                p=teaching.exercise(target,int(level)-1)
                sample=p['options'][0] if p['options'] else '0'
                answer=teaching.grade(target,int(level)-1,p['id'],sample,p['unit'])['answer']
                state=self.store.act(PROFILE,state['session_id'],state['revision'],'attempt',
                                     state['question']['id'],answer,p['unit'],checkpoint=state['checkpoint'])
                transfer=tutor.TRANSFER[target]
                state=self.store.act(PROFILE,state['session_id'],state['revision'],'attempt',
                                     state['question']['id'],transfer[2],transfer[1],checkpoint=state['checkpoint'])
                r=self.store.enroll_review(PROFILE,state['session_id'],target,origin_checkpoint=state['checkpoint'])
                for i in range(5):
                    self.now=r['due_at']
                    r=self.status(state,r)
                    # This is an end-to-end persistence test, not a blind exam.
                    _,ref=q._item(target,i,r['review_id'])
                    r=self.submit(state,r,ref,r['question']['unit'])
                    self.assertTrue(r['passed'])
                    self.assertEqual(r['delayed_correct_count'],i+1)
                self.assertTrue(r['exhausted'])
                self.assertEqual(self.status(state,r)['revision'],5)

    def test_immediate_remediation_and_reset(self):
        origin=self.origin(success=False)
        r=self.enroll(origin)
        self.assertTrue(r['due'])
        r=self.submit(origin,r,'184')
        self.assertTrue(r['passed'])
        self.assertEqual(r['delayed_correct_count'],0)
        self.assertEqual(r['history'][0]['delay_seconds'],0)
        self.now=r['due_at']
        r=self.status(origin,r)
        r=self.submit(origin,r,'0')
        self.assertFalse(r['passed'])
        self.assertEqual(r['consecutive_correct'],0)
        self.assertEqual(r['due_at'],self.now+DAY)
        self.now=r['due_at']
        r=self.submit(origin,self.status(origin,r),'232')
        self.assertEqual(r['delayed_correct_count'],1)
        self.assertEqual(r['due_at'],self.now+3*DAY)

    def test_origin_advance_and_duplicate(self):
        o=self.origin()
        r=self.enroll(o)
        with self.assertRaises(ValueError):
            self.enroll(o)
        p=teaching.exercise('computing:2',3)
        ans=teaching.grade('computing:2',3,p['id'],'0',p['unit'])['answer']
        newer=self.store.act(PROFILE,o['session_id'],o['revision'],'attempt',o['question']['id'],ans,p['unit'],checkpoint=o['checkpoint'])
        with self.assertRaises(ValueError):
            self.status(o,r)
        self.assertEqual(self.status(newer,r)['revision'],0)

    def test_premature_and_invalid_responses(self):
        o=self.origin();r=self.enroll(o)
        with self.assertRaises(ValueError):
            self.store.submit_review(PROFILE,r['review_id'],0,'fake','184','bits',
                                      checkpoint=r['checkpoint'],origin_checkpoint=o['checkpoint'])
        self.now=r['due_at'];r=self.status(o,r)
        for invalid in ('1/0','1e3',None):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    self.submit(o,r,invalid)
                self.assertEqual(self.status(o,r),r)
        newer=self.submit(o,r,'184','wrong')
        self.assertFalse(newer['passed'])
        self.assertEqual(newer['revision'],1)
        with self.assertRaises(ValueError):
            self.submit(o,r,'184')

    def test_incomplete_target_profile_scope_and_clock(self):
        fresh=self.store.start(PROFILE,'computing')
        with self.assertRaises(ValueError):
            self.enroll(fresh)
        o=self.origin();r=self.enroll(o)
        with self.assertRaises(ValueError):
            self.store.review_status('other',r['review_id'],checkpoint=r['checkpoint'],origin_checkpoint=o['checkpoint'])
        self.now-=1
        with self.assertRaises(ValueError):
            self.status(o,r)

    def test_encrypted_record_and_review_rollback(self):
        o=self.origin();r=self.enroll(o)
        dbfile=self.directory/'technology-protected-v1.sqlite3'
        backup=self.root/'prior.sqlite3'
        shutil.copyfile(dbfile,backup)
        self.now=r['due_at'];r=self.status(o,r)
        marker='123456789012345678'
        newer=self.submit(o,r,marker)
        self.assertFalse(newer['passed'])
        self.assertNotIn(marker.encode(),dbfile.read_bytes())
        saved=self.root/'current.sqlite3'
        shutil.copyfile(dbfile,saved)
        shutil.copyfile(backup,dbfile)
        with self.assertRaises(ValueError):
            self.status(o,newer)
        self.assertEqual(self.status(o,r)['revision'],0) # both old authentic values restored
        shutil.copyfile(saved,dbfile)
        with closing(sqlite3.connect(dbfile)) as db,db:
            enc=db.execute(f'SELECT payload FROM {retention.TABLE} WHERE id=?',(newer['review_id'],)).fetchone()[0]
            db.execute(f'UPDATE {retention.TABLE} SET payload=? WHERE id=?',
                       (enc[:-1]+bytes([enc[-1]^1]),newer['review_id']))
        with self.assertRaises(ValueError):
            self.status(o,newer)

    def test_replay_drift_and_origin_backward_compatibility(self):
        o=self.origin();r=self.enroll(o)
        self.now=r['due_at']
        r=self.submit(o,self.status(o,r),'184')
        with patch.object(retention,'INTERVALS',(1,4,7,14,30)):
            with self.assertRaisesRegex(ValueError,'does not match replay'):
                self.status(o,r)
        self.assertEqual(self.status(o,r)['revision'],1)
        from tools.athena_technology_protected import ProtectedTechnologyProgressStore
        original=ProtectedTechnologyProgressStore(self.directory,KEY,clock=lambda:self.now)
        resumed=original.resume(PROFILE,o['session_id'],checkpoint=o['checkpoint'])
        self.assertEqual(resumed['revision'],o['revision'])
        self.assertEqual(resumed['history'],o['history'])

    def test_concurrent_submissions(self):
        o=self.origin();r=self.enroll(o)
        self.now=r['due_at'];r=self.status(o,r)
        gate=threading.Barrier(2)
        def execute():
            s=self.reopen()
            gate.wait(timeout=5)
            try:
                return self.submit(o,r,'184',store=s)
            except ValueError:
                return None
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures=[pool.submit(execute) for _ in range(2)]
            result=[f.result(timeout=10) for f in futures]
        valid=[v for v in result if v is not None]
        self.assertEqual(len(valid),1)
        self.assertEqual(self.status(o,valid[0])['revision'],1)


if __name__=='__main__':
    unittest.main()
