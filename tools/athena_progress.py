"""Persistent guided-practice sessions; not learner identity or mastery certification."""
from contextlib import closing
import hashlib
import hmac
import json
import secrets
import sqlite3
import re
from athena_adaptive_pedagogy import ScienceTutor
from logos_code_execution_policy import canonical

VERSION = 'athena-progress-v1'


class ProgressStore:
    def __init__(self, path, key):
        if not isinstance(key, bytes) or len(key) < 32:
            raise ValueError('strong local integrity key required')
        self._path, self._key = path, key
        with closing(self._connect()) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, payload BLOB NOT NULL, tag TEXT NOT NULL)')

    def _connect(self):
        return sqlite3.connect(self._path, timeout=5)

    def _tag(self, raw):
        return hmac.new(self._key, b'athena-progress-v1\0'+raw, hashlib.sha256).hexdigest()

    def _save(self, db, payload, *, new=False):
        raw = canonical(payload)
        values = (raw, self._tag(raw), payload['id'])
        db.execute('INSERT INTO sessions (payload,tag,id) VALUES (?,?,?)' if new else
                   'UPDATE sessions SET payload=?,tag=? WHERE id=?', values)

    def _load(self, db, ident):
        if not isinstance(ident, str) or not re.fullmatch(r'[0-9a-f]{32}', ident):
            raise ValueError('invalid session ID')
        row = db.execute('SELECT payload,tag FROM sessions WHERE id=?', (ident,)).fetchone()
        if (row is None or not isinstance(row[0], bytes) or len(row[0]) > 8192
                or not isinstance(row[1], str) or not hmac.compare_digest(self._tag(row[0]), row[1])):
            raise ValueError('missing or unauthenticated progress')
        payload = json.loads(row[0])
        if payload['id'] != ident or payload['version'] != VERSION or len(payload['events']) > 8:
            raise ValueError('progress scope or version mismatch')
        tutor = ScienceTutor(payload['target'], payload['seed'])
        for event in payload['events']:
            tutor.act(*event)
        return payload, tutor

    @staticmethod
    def _view(payload, tutor):
        status = tutor.status()
        practice = status['results'].get('practice')
        return {**status, 'session_id': payload['id'], 'revision': len(payload['events']),
                'practice_and_near_transfer_observed': practice in ('unassisted_first_attempt', 'correct_after_support_or_retry') and status['near_transfer_observed'],
                'learner_identity_verified': False, 'retention_verified': False}

    def start(self, target, seed):
        tutor = ScienceTutor(target, seed)
        payload = {'id': secrets.token_hex(16), 'version': VERSION, 'target': target, 'seed': seed, 'events': []}
        with closing(self._connect()) as db, db:
            self._save(db, payload, new=True)
        return self._view(payload, tutor)

    def resume(self, ident):
        with closing(self._connect()) as db:
            return self._view(*self._load(db, ident))

    def act(self, ident, revision, action, question_id, response=None):
        if type(revision) is not int or revision < 0:
            raise ValueError('invalid revision')
        with closing(self._connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            payload, tutor = self._load(db, ident)
            if revision != len(payload['events']) or revision >= 8:
                raise ValueError('stale revision or event limit')
            result = tutor.act(action, question_id, response)
            payload['events'].append([action, question_id, response])
            self._save(db, payload)
            return {**self._view(payload, tutor), 'feedback': result['feedback']}
