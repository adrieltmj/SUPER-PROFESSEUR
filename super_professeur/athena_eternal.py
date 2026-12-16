"""Persistent, owner-scoped scientific journals; callers must authenticate owners."""
import json
import re
from .scientific_learning import LearningJournal, MAX_EVENTS

EMPTY_HEAD = '0'*64
MAX_JOURNALS = 100
MAX_BYTES = 4*1024*1024


def _key(user_id, journal_id):
    if type(user_id) is not int or not 1 <= user_id <= 2**63-1:
        raise ValueError('Invalid owner')
    if not isinstance(journal_id, str) or not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,79}', journal_id):
        raise ValueError('Invalid journal ID')
    return user_id, journal_id


def _encode(event):
    return json.dumps(event, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


class AthenaMemory:
    def __init__(self, store):
        self.store = store

    def initialize(self):
        with self.store.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS athena_journals (user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, journal_id TEXT NOT NULL, head TEXT NOT NULL, event_count INTEGER NOT NULL, PRIMARY KEY(user_id,journal_id))')
            db.execute('CREATE TABLE IF NOT EXISTS athena_events (user_id INTEGER NOT NULL, journal_id TEXT NOT NULL, seq INTEGER NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(user_id,journal_id,seq), FOREIGN KEY(user_id,journal_id) REFERENCES athena_journals(user_id,journal_id) ON DELETE CASCADE)')

    def _read(self, db, key):
        header = db.execute('SELECT head,event_count FROM athena_journals WHERE user_id=? AND journal_id=?',key).fetchone()
        if header is None:
            return None
        rows = db.execute('SELECT seq,payload FROM athena_events WHERE user_id=? AND journal_id=? ORDER BY seq LIMIT ?',(*key,MAX_EVENTS+1)).fetchall()
        if not 1 <= len(rows) <= MAX_EVENTS or len(rows)!=header['event_count'] or any(r['seq']!=i for i,r in enumerate(rows)):
            raise ValueError('Journal sequence mismatch')
        if sum(len(r['payload'].encode('utf-8')) for r in rows)>MAX_BYTES:
            raise ValueError('Journal size exceeds bound')
        events = LearningJournal([json.loads(r['payload']) for r in rows]).export()
        if events[-1]['sha256'] != header['head']:
            raise ValueError('Journal head mismatch')
        return events

    def load(self, user_id, journal_id, trusted_head=None):
        key = _key(user_id,journal_id)
        with self.store.connect() as db:
            db.execute('BEGIN')
            events = self._read(db,key)
        if events is None:
            raise LookupError('Journal unavailable')
        head = events[-1]['sha256']
        if trusted_head is not None and head != trusted_head:
            raise ValueError('Trusted head mismatch')
        return dict(events=events, head=head, event_count=len(events), training_authorized=False)

    def save(self, user_id, journal_id, events, expected_head=EMPTY_HEAD):
        key = _key(user_id,journal_id)
        if not isinstance(expected_head,str) or not re.fullmatch(r'[0-9a-f]{64}',expected_head):
            raise ValueError('Invalid expected head')
        if not isinstance(events,list) or not 1<=len(events)<=MAX_EVENTS:
            raise ValueError('Invalid event count')
        encoded = [_encode(e) for e in events]
        if sum(len(e.encode('utf-8')) for e in encoded)>MAX_BYTES:
            raise ValueError('Journal size exceeds bound')
        new = LearningJournal(events).export()
        head = new[-1]['sha256']
        with self.store.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT 1 FROM users WHERE id=?',(user_id,)).fetchone() is None:
                raise LookupError('Owner unavailable')
            old = self._read(db,key)
            actual = old[-1]['sha256'] if old else EMPTY_HEAD
            if expected_head != actual:
                raise ValueError('Stale journal head')
            if old is None:
                if db.execute('SELECT count(*) FROM athena_journals WHERE user_id=?',(user_id,)).fetchone()[0]>=MAX_JOURNALS:
                    raise ValueError('Journal capacity reached')
                db.execute('INSERT INTO athena_journals VALUES(?,?,?,?)',(*key,head,len(new)))
                old=[]
            elif len(new)<len(old) or new[:len(old)]!=old:
                raise ValueError('Journal history cannot be replaced')
            for i in range(len(old),len(new)):
                db.execute('INSERT INTO athena_events VALUES(?,?,?,?)',(*key,i,_encode(new[i])))
            db.execute('UPDATE athena_journals SET head=?,event_count=? WHERE user_id=? AND journal_id=?',(head,len(new),*key))
        return dict(head=head,event_count=len(new),appended=len(new)-len(old),training_authorized=False)
