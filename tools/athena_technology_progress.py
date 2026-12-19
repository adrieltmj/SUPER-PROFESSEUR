"""Local technology progress with authenticated replay; not identity or retention proof."""
from contextlib import closing
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import time

if __package__:
    from .athena_technology_tutor import TechnologyTutor
    from .logos_code_execution_policy import canonical, sha
else:
    from athena_technology_tutor import TechnologyTutor
    from logos_code_execution_policy import canonical, sha

VERSION = 'athena-technology-progress-v1'
TABLE = 'athena_technology_sessions_v1'
DAY = 86400
MAX_EVENTS = 48  # At most 6 levels * 2 phases * (one hint + 3 attempts).
MAX_PAYLOAD = 65536
MAX_TIME = 2**63-1-DAY
PROFILE = re.compile(r'[A-Za-z0-9_-]{1,64}')
IDENT = re.compile(r'[0-9a-f]{32}')
TAG = re.compile(r'[0-9a-f]{64}')


def _profile(value):
    if not isinstance(value,str) or not PROFILE.fullmatch(value):
        raise ValueError('invalid local profile identifier')
    return value


def _ident(value):
    if not isinstance(value,str) or not IDENT.fullmatch(value):
        raise ValueError('invalid session identifier')
    return value


def _time(value):
    if type(value) is not int or not 0 <= value <= MAX_TIME:
        raise ValueError('invalid clock')
    return value


class TechnologyProgressStore:
    """Caller supplies a local database file, secret key and pseudonymous profile.

    Profile filtering is not user authentication. The MAC detects selected local
    modifications, not rollback/deletion, and the file is not encrypted.
    """
    def __init__(self,path,key,*,clock=lambda: int(time.time())):
        if not isinstance(key,bytes) or len(key)<32 or not callable(clock):
            raise ValueError('local integrity key (at least 32 bytes) and clock required')
        try:
            path=os.fspath(path)
        except TypeError as error:
            raise ValueError('persistent database path required') from error
        if not isinstance(path,str) or not path or path==':memory:' or path.startswith('file:'):
            raise ValueError('persistent database file required')
        self._path,self._key,self._clock=path,key,clock
        with closing(self._connect()) as db, db:
            db.execute(f'CREATE TABLE IF NOT EXISTS {TABLE} ('
                       'id TEXT PRIMARY KEY, profile TEXT NOT NULL, updated_at INTEGER NOT NULL, '
                       'payload BLOB NOT NULL, tag TEXT NOT NULL)')
            db.execute(f'CREATE INDEX IF NOT EXISTS {TABLE}_profile_time '
                       f'ON {TABLE} (profile, updated_at DESC, id ASC)')

    def _connect(self):
        return sqlite3.connect(self._path,timeout=5)

    def _now(self):
        return _time(self._clock())

    def _tag(self,raw):
        return hmac.new(self._key,VERSION.encode()+b'\0'+raw,hashlib.sha256).hexdigest()

    def _write(self,db,payload,*,new=False):
        raw=canonical(payload)
        if len(raw)>MAX_PAYLOAD:
            raise ValueError('progress payload exceeds bound')
        values=(payload['profile'],payload['updated_at'],raw,self._tag(raw),payload['id'])
        cursor=db.execute(
            f'INSERT INTO {TABLE} (profile,updated_at,payload,tag,id) VALUES (?,?,?,?,?)' if new else
            f'UPDATE {TABLE} SET profile=?,updated_at=?,payload=?,tag=? WHERE id=?',values)
        if cursor.rowcount!=1:
            raise ValueError('progress write failed')

    def _decode(self,row,profile,ident):
        if row is None:
            raise ValueError('missing or unauthenticated technology session')
        stored_id,stored_profile,stored_at,raw,tag=row
        if (stored_id!=ident or stored_profile!=profile or not isinstance(raw,bytes)
                or len(raw)>MAX_PAYLOAD or not isinstance(tag,str) or not TAG.fullmatch(tag)
                or not hmac.compare_digest(self._tag(raw),tag)):
            raise ValueError('missing or unauthenticated technology session')
        p=json.loads(raw)
        expected={'version','id','profile','discipline','start_level','seed',
                  'created_at','updated_at','events','state_sha'}
        if (not isinstance(p,dict) or set(p)!=expected or p['version']!=VERSION or
                p['id']!=ident or p['profile']!=profile or p['updated_at']!=stored_at
                or type(p['events']) is not list or len(p['events'])>MAX_EVENTS):
            raise ValueError('progress schema or scope mismatch')
        _ident(p['id']); _profile(p['profile'])
        created,updated=_time(p['created_at']),_time(p['updated_at'])
        tutor=TechnologyTutor(p['discipline'],p['start_level'],p['seed'])
        last=created
        reviews={}
        for event in p['events']:
            if not isinstance(event,dict) or set(event)!={'at','action','question_id','response','unit'}:
                raise ValueError('invalid saved event')
            at=_time(event['at'])
            if not last<=at<=updated:
                raise ValueError('nonmonotonic saved event')
            last=at
            self._apply(tutor,event,reviews)
        if last!=updated or sha(tutor.status())!=p['state_sha']:
            raise ValueError('saved state does not match replay (possible version drift)')
        return p,tutor,reviews

    def _load(self,db,profile,ident):
        _profile(profile); _ident(ident)
        row=db.execute(f'SELECT id,profile,updated_at,payload,tag FROM {TABLE} '
                       'WHERE id=? AND profile=?',(ident,profile)).fetchone()
        return self._decode(row,profile,ident)

    @staticmethod
    def _apply(tutor,event,reviews):
        before=tutor.status()
        outcome=tutor.act(event['action'],event['question_id'],event['response'],event['unit'])
        target=before['target']
        if before['phase']=='transfer' and 'advance_allowed' in outcome['history'].get(target,{}):
            record=outcome['history'][target]
            passed=record['advance_allowed']
            reviews[target]={'target':target,'completed_at':event['at'],
                             'due_at':event['at']+(DAY if passed else 0),
                             'reason':'refresh_after_progress' if passed else 'review_needed'}
        return outcome

    @staticmethod
    def _view(p,tutor,reviews,now):
        if now<p['updated_at']:
            raise ValueError('clock moved backwards')
        scheduled=[{**r,'due':now>=r['due_at']} for r in reviews.values()]
        scheduled.sort(key=lambda r:(r['due_at'],r['target']))
        return {**tutor.status(),'profile':p['profile'],'session_id':p['id'],
                'revision':len(p['events']),'created_at':p['created_at'],'updated_at':p['updated_at'],
                'review_recommendations':scheduled,'learner_identity_verified':False,
                'retention_verified':False,'mastery_certified':False}

    def start(self,profile,discipline,start_level=1,seed=0):
        profile=_profile(profile)
        tutor=TechnologyTutor(discipline,start_level,seed)
        now=self._now()
        payload={'version':VERSION,'id':secrets.token_hex(16),'profile':profile,'discipline':discipline,
                 'start_level':start_level,'seed':seed,'created_at':now,'updated_at':now,
                 'events':[],'state_sha':sha(tutor.status())}
        with closing(self._connect()) as db, db:
            self._write(db,payload,new=True)
        return self._view(payload,tutor,{},now)

    def resume(self,profile,ident):
        now=self._now()
        with closing(self._connect()) as db:
            p,tutor,reviews=self._load(db,profile,ident)
            return self._view(p,tutor,reviews,now)

    def act(self,profile,ident,revision,action,question_id,response=None,unit=None):
        if type(revision) is not int or not 0<=revision<MAX_EVENTS:
            raise ValueError('invalid revision or event limit')
        with closing(self._connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            p,tutor,reviews=self._load(db,profile,ident)
            if revision!=len(p['events']):
                raise ValueError('stale revision')
            now=self._now()
            if now<p['updated_at']:
                raise ValueError('clock moved backwards')
            event={'at':now,'action':action,'question_id':question_id,'response':response,'unit':unit}
            outcome=self._apply(tutor,event,reviews)
            p['events'].append(event)
            p['updated_at']=now
            p['state_sha']=sha(tutor.status())
            self._write(db,p)
            return {**self._view(p,tutor,reviews,now),'feedback':outcome['feedback']}

    def list_sessions(self,profile,*,limit=20,offset=0):
        """Bounded page of authenticated summaries, not a merged skill transcript."""
        _profile(profile)
        if type(limit) is not int or not 1<=limit<=50 or type(offset) is not int or not 0<=offset<=100000:
            raise ValueError('invalid pagination')
        now=self._now()
        with closing(self._connect()) as db:
            rows=db.execute(f'SELECT id,profile,updated_at,payload,tag FROM {TABLE} WHERE profile=? '
                            'ORDER BY updated_at DESC,id ASC LIMIT ? OFFSET ?',(profile,limit+1,offset)).fetchall()
            entries=[]
            for row in rows[:limit]:
                p,tutor,reviews=self._decode(row,profile,row[0])
                v=self._view(p,tutor,reviews,now)
                entries.append({k:v[k] for k in ('session_id','discipline','level','target','phase','revision',
                                                'created_at','updated_at','levels_with_progression_evidence',
                                                'recommended_target','review_recommendations')})
        return {'profile':profile,'sessions':entries,'next_offset':offset+limit if len(rows)>limit else None,
                'learner_identity_verified':False,'mastery_certified':False}
