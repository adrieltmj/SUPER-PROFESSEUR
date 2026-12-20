"""Opt-in encrypted local storage with externally retained exact checkpoints.

POSIX private-directory backend. The caller owns the secret key and the latest
checkpoints; reverting BOTH the database and external checkpoint is undetectable.
No legacy database is read, modified, or migrated by this module.
"""
from contextlib import closing
import hashlib
import hmac
import os
from pathlib import Path
import secrets
import sqlite3
import stat
import time

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

if __package__:
    from .athena_technology_progress import (
        TechnologyProgressStore, TechnologyTutor, VERSION, MAX_EVENTS, MAX_PAYLOAD,
        canonical, sha, _profile, _ident, _time,
    )
else:
    from athena_technology_progress import (
        TechnologyProgressStore, TechnologyTutor, VERSION, MAX_EVENTS, MAX_PAYLOAD,
        canonical, sha, _profile, _ident, _time,
    )

FORMAT = 'athena-protected-progress-v1'
FILENAME = 'technology-protected-v1.sqlite3'
TABLE = 'protected_sessions'
NONCE_BYTES = 12


def _mac(key, label, value):
    return hmac.new(key, label+b'\0'+canonical(value), hashlib.sha256).hexdigest()


def _private(path, *, directory):
    s = path.lstat()
    kind = stat.S_ISDIR(s.st_mode) if directory else stat.S_ISREG(s.st_mode)
    if not kind or s.st_uid != os.getuid() or s.st_mode & 0o077:
        raise ValueError('private, owned, non-symlink local path required')
    if not directory and s.st_nlink != 1:
        raise ValueError('hard-linked database refused')


class ProtectedTechnologyProgressStore(TechnologyProgressStore):
    """Separate format; use latest checkpoint from trusted storage on every access.

    A checkpoint is not a password, identity credential, or independent timestamp.
    A write is committed before its successor checkpoint is returned. The caller
    must persist that checkpoint outside the database rollback domain.
    """
    def __init__(self, directory, key, *, clock=lambda: int(time.time())):
        if os.name != 'posix' or not hasattr(os,'O_NOFOLLOW'):
            raise ValueError('private-directory implementation requires POSIX')
        if type(key) is not bytes or len(key)!=32 or not callable(clock):
            raise ValueError('32 random secret bytes and callable clock required')
        if not os.fspath(directory):
            raise ValueError('explicit private directory required')
        self._directory = Path(os.path.abspath(directory))
        self._directory.mkdir(mode=0o700,exist_ok=True)
        _private(self._directory,directory=True)
        self._path = self._directory/FILENAME
        self._clock = clock
        created = False
        try:
            fd = os.open(self._path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            os.close(fd)
            created = True
        except FileExistsError:
            pass
        _private(self._path,directory=False)
        # A fresh exclusive file may be initialized; existing unknown files are
        # only inspected and refused, never converted or reinitialized.
        with closing(self._connect()) as db, db:
            if created:
                salt,dbid = secrets.token_bytes(32),secrets.token_hex(16)
                self._derive(key,salt,dbid)
                db.execute('BEGIN IMMEDIATE')
                db.execute('CREATE TABLE protected_meta (singleton INTEGER PRIMARY KEY CHECK(singleton=1), '
                           'format TEXT NOT NULL, salt BLOB NOT NULL, database_id TEXT NOT NULL, check_tag TEXT NOT NULL)')
                db.execute(f'CREATE TABLE {TABLE} (id TEXT PRIMARY KEY, profile TEXT NOT NULL, '
                           'updated_at INTEGER NOT NULL, payload BLOB NOT NULL)')
                db.execute('INSERT INTO protected_meta VALUES (1,?,?,?,?)',
                           (FORMAT,salt,dbid,self._meta_tag(salt,dbid)))
            else:
                try:
                    row=db.execute('SELECT format,salt,database_id,check_tag FROM protected_meta WHERE singleton=1').fetchone()
                except sqlite3.DatabaseError as error:
                    raise ValueError('unrecognized protected store; existing file preserved') from error
                if row is None:
                    raise ValueError('unrecognized protected store; existing file preserved')
                fmt,salt,dbid,tag=row
                if fmt!=FORMAT or type(salt) is not bytes or len(salt)!=32:
                    raise ValueError('unrecognized protected store format')
                _ident(dbid)
                self._derive(key,salt,dbid)
                if not isinstance(tag,str) or not tag.isascii() or not hmac.compare_digest(tag,self._meta_tag(salt,dbid)):
                    raise ValueError('wrong protected store key or metadata')
            self._meta_values=(FORMAT,salt,dbid,self._meta_tag(salt,dbid))

    def _derive(self,key,salt,dbid):
        self._dbid=dbid
        derived=HKDF(algorithm=hashes.SHA256(),length=96,salt=salt,
                     info=FORMAT.encode()).derive(key)
        self._aead=AESGCM(derived[:32])
        self._key=derived[32:64]  # V6's internal replay MAC
        self._checkpoint_key=derived[64:]

    def _meta_tag(self,salt,dbid):
        return _mac(self._checkpoint_key,b'metadata',[FORMAT,salt.hex(),dbid])

    def _connect(self):
        _private(self._directory,directory=True)
        _private(self._path,directory=False)
        # Do not create a new empty database if a known file disappeared.
        db=sqlite3.connect(self._path.as_uri()+'?mode=rw',uri=True,timeout=5)
        if hasattr(self,'_meta_values'):
            try:
                row=db.execute('SELECT format,salt,database_id,check_tag FROM protected_meta WHERE singleton=1').fetchone()
                if row!=self._meta_values:
                    raise ValueError('protected store metadata changed')
            except Exception:
                db.close()
                raise
        return db

    def _aad(self,ident,profile,updated):
        return canonical([FORMAT,self._dbid,ident,profile,updated])

    def _write(self,db,payload,*,new=False):
        raw=canonical(payload)
        if len(raw)>MAX_PAYLOAD:
            raise ValueError('progress payload exceeds bound')
        ident,profile,updated=payload['id'],payload['profile'],payload['updated_at']
        nonce=secrets.token_bytes(NONCE_BYTES)
        enc=nonce+self._aead.encrypt(nonce,raw,self._aad(ident,profile,updated))
        values=(profile,updated,enc,ident)
        cursor=db.execute(
            f'INSERT INTO {TABLE} (profile,updated_at,payload,id) VALUES (?,?,?,?)' if new else
            f'UPDATE {TABLE} SET profile=?,updated_at=?,payload=? WHERE id=?',values)
        if cursor.rowcount!=1:
            raise ValueError('protected progress write failed')

    def _load(self,db,profile,ident):
        _profile(profile); _ident(ident)
        row=db.execute(f'SELECT id,profile,updated_at,payload FROM {TABLE} WHERE id=? AND profile=?',
                       (ident,profile)).fetchone()
        if row is None:
            raise ValueError('missing protected session')
        stored_id,stored_profile,updated,enc=row
        _time(updated)
        if stored_id!=ident or stored_profile!=profile or type(enc) is not bytes or not NONCE_BYTES+16<=len(enc)<=MAX_PAYLOAD+NONCE_BYTES+16:
            raise ValueError('invalid encrypted session')
        try:
            raw=self._aead.decrypt(enc[:NONCE_BYTES],enc[NONCE_BYTES:],self._aad(ident,profile,updated))
        except InvalidTag as error:
            raise ValueError('encrypted progress authentication failed') from error
        return super()._decode((ident,profile,updated,raw,self._tag(raw)),profile,ident)

    def _checkpoint(self,p):
        public={'format':FORMAT,'database_id':self._dbid,'session_id':p['id'],
                'profile':p['profile'],'revision':len(p['events']),
                'record_tag':_mac(self._checkpoint_key,b'record',p)}
        return {**public,'auth':_mac(self._checkpoint_key,b'checkpoint',public)}

    def _verify_checkpoint(self,p,checkpoint):
        expected=self._checkpoint(p)
        if type(checkpoint) is not dict or type(checkpoint.get('revision')) is not int or checkpoint!=expected:
            raise ValueError('latest external checkpoint required; database and checkpoint disagree')

    def _protected_view(self,p,tutor,reviews,now):
        return {**self._view(p,tutor,reviews,now),'checkpoint':self._checkpoint(p),
                'storage_format':FORMAT,'encrypted_payload':True,
                'external_checkpoint_must_be_retained':True}

    def start(self,profile,discipline,start_level=1,seed=0):
        profile=_profile(profile)
        tutor=TechnologyTutor(discipline,start_level,seed)
        now=self._now()
        p={'version':VERSION,'id':secrets.token_hex(16),'profile':profile,'discipline':discipline,
           'start_level':start_level,'seed':seed,'created_at':now,'updated_at':now,'events':[],
           'state_sha':sha(tutor.status())}
        with closing(self._connect()) as db,db:
            self._write(db,p,new=True)
            view=self._protected_view(p,tutor,{},now)
        return view

    def resume(self,profile,ident,*,checkpoint):
        with closing(self._connect()) as db:
            p,tutor,reviews=self._load(db,profile,ident)
            self._verify_checkpoint(p,checkpoint)
            return self._protected_view(p,tutor,reviews,self._now())

    def act(self,profile,ident,revision,action,question_id,response=None,unit=None,*,checkpoint):
        if type(revision) is not int or not 0<=revision<MAX_EVENTS:
            raise ValueError('invalid revision or event limit')
        with closing(self._connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            p,tutor,reviews=self._load(db,profile,ident)
            self._verify_checkpoint(p,checkpoint)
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
            result={**self._protected_view(p,tutor,reviews,now),'feedback':outcome['feedback']}
        return result

    def list_sessions(self,profile,*,checkpoints):
        """Verify up to 50 externally known sessions, not database completeness."""
        _profile(profile)
        if type(checkpoints) is not list or len(checkpoints)>50:
            raise ValueError('bounded external checkpoint list required')
        seen=set()
        with closing(self._connect()) as db:
            db.execute('BEGIN')
            now=self._now()
            result=[]
            for checkpoint in checkpoints:
                if type(checkpoint) is not dict:
                    raise ValueError('invalid checkpoint')
                ident=_ident(checkpoint.get('session_id'))
                if ident in seen:
                    raise ValueError('duplicate checkpoint')
                seen.add(ident)
                p,tutor,reviews=self._load(db,profile,ident)
                self._verify_checkpoint(p,checkpoint)
                v=self._protected_view(p,tutor,reviews,now)
                result.append({k:v[k] for k in ('session_id','discipline','level','target','phase','revision',
                                               'updated_at','review_recommendations')})
        return {'profile':profile,'sessions':result,'scope':'provided_checkpoints_only',
                'database_completeness_verified':False,'learner_identity_verified':False,'mastery_certified':False}
