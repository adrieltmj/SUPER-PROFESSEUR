"""Encrypted, checkpointed delayed practice on protected technology sessions.

Five distinct revision variants per target. Timing and success are local teaching
observations, not independently verified retention, identity or mastery.
"""
from contextlib import closing
import hashlib
import hmac
import json
import secrets
import time

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

if __package__:
    from .athena_technology_protected import ProtectedTechnologyProgressStore
    from .athena_technology_progress import DAY, MAX_PAYLOAD, canonical, sha, _ident, _profile, _time
    from . import athena_technology_review_questions as questions
else:
    from athena_technology_protected import ProtectedTechnologyProgressStore
    from athena_technology_progress import DAY, MAX_PAYLOAD, canonical, sha, _ident, _profile, _time
    import athena_technology_review_questions as questions

FORMAT='athena-technology-retention-v1'
TABLE='protected_technology_reviews_v1'
INTERVALS=(1,3,7,14,30)
MAX_REVIEWS=questions.COUNT
# Retain a day-30 scheduling margin beyond the existing clock bound.
MAX_REVIEW_TIME=2**63-1-30*DAY


def _bounded_time(value):
    _time(value)
    if value>MAX_REVIEW_TIME:
        raise ValueError('review clock exceeds scheduling bound')
    return value


class TechnologyRetentionStore(ProtectedTechnologyProgressStore):
    """Opt-in additive review table; caller retains origin AND review checkpoints."""
    def __init__(self,directory,key,*,clock=lambda: int(time.time())):
        super().__init__(directory,key,clock=clock)
        derived=HKDF(algorithm=hashes.SHA256(),length=64,salt=self._meta_values[1],
                     info=FORMAT.encode()).derive(key)
        self._review_aead=AESGCM(derived[:32])
        self._review_key=derived[32:]
        with closing(self._connect()) as db,db:
            db.execute(f'CREATE TABLE IF NOT EXISTS {TABLE} (id TEXT PRIMARY KEY, profile TEXT NOT NULL, '
                       'scope_tag TEXT NOT NULL UNIQUE, updated_at INTEGER NOT NULL, payload BLOB NOT NULL)')

    def _review_now(self):
        return _bounded_time(self._now())

    def _mac(self,label,value):
        return hmac.new(self._review_key,label+b'\0'+canonical(value),hashlib.sha256).hexdigest()

    def _scope(self,profile,origin_id,target):
        return self._mac(b'scope',[profile,origin_id,target])

    def _aad_review(self,ident,profile,scope,at):
        return canonical([FORMAT,self._dbid,ident,profile,scope,at])

    def _checkpoint_review(self,p):
        public={'format':FORMAT,'database_id':self._dbid,'review_id':p['id'],'profile':p['profile'],
                'revision':len(p['events']),'record_tag':self._mac(b'record',p)}
        return {**public,'auth':self._mac(b'checkpoint',public)}

    def _verify_review_checkpoint(self,p,checkpoint):
        if (type(checkpoint) is not dict or type(checkpoint.get('revision')) is not int
                or checkpoint!=self._checkpoint_review(p)):
            raise ValueError('latest external review checkpoint required')

    def _origin(self,db,profile,origin_id,target,origin_checkpoint,now):
        if not isinstance(target,str) or (target not in questions.CALCULATIONS and target not in questions.CONCEPTS):
            raise ValueError('unknown technology review target')
        p,tutor,reviews=self._load(db,profile,origin_id)
        self._verify_checkpoint(p,origin_checkpoint)
        if now<p['updated_at'] or target not in reviews:
            raise ValueError('completed target and monotonic clock required')
        r=reviews[target]
        # Only the enrolled target evidence is bound, allowing later origin levels.
        evidence=sha([target,tutor.status()['history'][target],r])
        return {'completed_at':r['completed_at'],'initial_due_at':r['due_at'],
                'initial_reason':r['reason'],'evidence':evidence}

    def _write_review(self,db,p,*,new=False):
        raw=canonical(p)
        if len(raw)>MAX_PAYLOAD:
            raise ValueError('review record exceeds bound')
        scope=self._scope(p['profile'],p['origin_id'],p['target'])
        nonce=secrets.token_bytes(12)
        encrypted=nonce+self._review_aead.encrypt(nonce,raw,self._aad_review(p['id'],p['profile'],scope,p['updated_at']))
        values=(p['profile'],scope,p['updated_at'],encrypted,p['id'])
        cursor=db.execute(
            f'INSERT INTO {TABLE} (profile,scope_tag,updated_at,payload,id) VALUES (?,?,?,?,?)' if new else
            f'UPDATE {TABLE} SET profile=?,scope_tag=?,updated_at=?,payload=? WHERE id=?',values)
        if cursor.rowcount!=1:
            raise ValueError('review record write failed')

    def _read_review(self,db,profile,ident):
        _profile(profile);_ident(ident)
        row=db.execute(f'SELECT profile,scope_tag,updated_at,payload FROM {TABLE} WHERE id=? AND profile=?',
                       (ident,profile)).fetchone()
        if row is None:
            raise ValueError('missing technology review')
        stored_profile,scope,at,enc=row
        _bounded_time(at)
        if stored_profile!=profile or not isinstance(scope,str) or type(enc) is not bytes or not 28<=len(enc)<=MAX_PAYLOAD+28:
            raise ValueError('invalid encrypted review')
        try:
            raw=self._review_aead.decrypt(enc[:12],enc[12:],self._aad_review(ident,profile,scope,at))
        except InvalidTag as error:
            raise ValueError('review authentication failed') from error
        p=json.loads(raw)
        expected={'format','id','profile','origin_id','target','origin','enrolled_at','updated_at','events','state_sha'}
        if (type(p) is not dict or set(p)!=expected or p['format']!=FORMAT or p['id']!=ident
                or p['profile']!=profile or p['updated_at']!=at or type(p['events']) is not list
                or len(p['events'])>MAX_REVIEWS or scope!=self._scope(profile,p['origin_id'],p['target'])):
            raise ValueError('review scope or schema mismatch')
        _ident(p['origin_id'])
        return p

    def _validate_origin(self,db,p,origin_checkpoint,now):
        if self._origin(db,p['profile'],p['origin_id'],p['target'],origin_checkpoint,now)!=p['origin']:
            raise ValueError('origin evidence changed')

    @staticmethod
    def _replay(p):
        origin=p['origin']
        enrolled=_bounded_time(p['enrolled_at'])
        last=_bounded_time(origin['completed_at'])
        due=_time(origin['initial_due_at'])
        if last>enrolled or due<last or origin['initial_reason'] not in ('refresh_after_progress','review_needed'):
            raise ValueError('invalid review origin timestamps')
        streak=0
        history=[]
        for index,event in enumerate(p['events']):
            if type(event) is not dict or set(event)!={'at','question_id','response','unit'}:
                raise ValueError('invalid review event')
            at=_bounded_time(event['at'])
            if at<max(due,last,enrolled):
                raise ValueError('premature or nonmonotonic saved review')
            passed=questions.grade(p['target'],index,p['id'],event['question_id'],event['response'],event['unit'])
            delay=at-last
            history.append({'at':at,'delay_seconds':delay,'passed':passed,
                            'delayed_correct_observed':passed and delay>=DAY,
                            'question_id':event['question_id']})
            streak=streak+1 if passed else 0
            last=at
            due=at+DAY*INTERVALS[min(streak,len(INTERVALS)-1)]
        if p['updated_at']!=(last if history else enrolled):
            raise ValueError('review state does not match replay')
        return history,streak,due

    def _view_review(self,p,now):
        history,streak,due_at=self._replay(p)
        if p['state_sha']!=sha([history,streak,due_at]):
            raise ValueError('review state does not match replay (possible version drift)')
        if now<p['updated_at']:
            raise ValueError('review clock moved backwards')
        exhausted=len(history)>=MAX_REVIEWS
        due=not exhausted and now>=due_at
        q=questions.exercise(p['target'],len(history),p['id']) if due else None
        return {'review_id':p['id'],'profile':p['profile'],'origin_session_id':p['origin_id'],
                'target':p['target'],'revision':len(history),'history':history,
                'due_at':None if exhausted else due_at,'due':due,'exhausted':exhausted,'question':q,
                'consecutive_correct':streak,'delayed_correct_count':sum(r['delayed_correct_observed'] for r in history),
                'checkpoint':self._checkpoint_review(p),'external_checkpoint_must_be_retained':True,
                'learner_identity_verified':False,'retention_certified':False,'mastery_certified':False,
                'independent_assessment':False}

    def enroll_review(self,profile,origin_id,target,*,origin_checkpoint):
        _profile(profile);_ident(origin_id)
        with closing(self._connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            now=self._review_now()
            origin=self._origin(db,profile,origin_id,target,origin_checkpoint,now)
            scope=self._scope(profile,origin_id,target)
            if db.execute(f'SELECT 1 FROM {TABLE} WHERE scope_tag=?',(scope,)).fetchone():
                raise ValueError('target already enrolled for this session')
            p={'format':FORMAT,'id':secrets.token_hex(16),'profile':profile,'origin_id':origin_id,
               'target':target,'origin':origin,'enrolled_at':now,'updated_at':now,'events':[]}
            p['state_sha']=sha(list(self._replay(p)))
            self._write_review(db,p,new=True)
            result=self._view_review(p,now)
        return result

    def review_status(self,profile,ident,*,checkpoint,origin_checkpoint):
        # Snapshot both reads of source and review in the same transaction.
        with closing(self._connect()) as db:
            db.execute('BEGIN')
            now=self._review_now()
            p=self._read_review(db,profile,ident)
            self._verify_review_checkpoint(p,checkpoint)
            self._validate_origin(db,p,origin_checkpoint,now)
            return self._view_review(p,now)

    def submit_review(self,profile,ident,revision,question_id,response,unit,*,checkpoint,origin_checkpoint):
        if type(revision) is not int or not 0<=revision<MAX_REVIEWS:
            raise ValueError('invalid technology review revision')
        with closing(self._connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            now=self._review_now()
            p=self._read_review(db,profile,ident)
            self._verify_review_checkpoint(p,checkpoint)
            self._validate_origin(db,p,origin_checkpoint,now)
            view=self._view_review(p,now)
            if revision!=view['revision'] or not view['due'] or question_id!=view['question']['id']:
                raise ValueError('stale, exhausted or premature review')
            passed=questions.grade(p['target'],revision,ident,question_id,response,unit)
            p['events'].append({'at':now,'question_id':question_id,'response':response,'unit':unit})
            p['updated_at']=now
            p['state_sha']=sha(list(self._replay(p)))
            result={**self._view_review(p,now),'passed':passed}
            self._write_review(db,p)
        return result
