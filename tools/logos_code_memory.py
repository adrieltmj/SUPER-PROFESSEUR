"""Local, scoped index of authenticated test evidence and operator-approved notes."""
import hashlib
import hmac
import json
import sqlite3
from contextlib import closing

from logos_code_context import terms
from logos_code_execution_policy import canonical, require_sha, validate_job, verify_evidence

SCHEMA = '''CREATE TABLE IF NOT EXISTS verified_notes (
    nonce TEXT PRIMARY KEY, scope TEXT NOT NULL, suite TEXT NOT NULL,
    candidate TEXT NOT NULL, evidence TEXT NOT NULL, note TEXT NOT NULL,
    job_json TEXT NOT NULL, record_json TEXT NOT NULL, tag TEXT NOT NULL, note_tag TEXT NOT NULL
)'''


def note_tag(key, scope, nonce, note, evidence):
    payload = canonical([scope, nonce, note, evidence])
    return hmac.new(key, b"logos-memory-v1\0" + payload, hashlib.sha256).hexdigest()


def connect(path):
    db = sqlite3.connect(path, timeout=5, isolation_level=None)
    db.execute(SCHEMA)
    return db


def remember(path, scope, note, job, record, tag, key):
    """Trusted caller supplies project scope and redacted note, not model claims.

    Authenticate evidence and consume the nonce in the same database transaction.
    A passing test is not proof that the note or the entire program is correct.
    """
    require_sha(scope)
    if not isinstance(note, str) or not note.strip() or len(note.encode('utf-8')) > 4096:
        raise ValueError('invalid note')
    validate_job(job)
    with closing(connect(path)) as db:
        db.execute('BEGIN IMMEDIATE')
        try:
            consumed = {job['nonce']} if db.execute(
                'SELECT 1 FROM verified_notes WHERE nonce=?', (job['nonce'],)).fetchone() else set()
            evidence = verify_evidence(job, record, tag, key, consumed)
            if not evidence['passed']:
                raise ValueError('failed tests cannot enter verified memory')
            db.execute('INSERT INTO verified_notes VALUES (?,?,?,?,?,?,?,?,?,?)',
                       (job['nonce'], scope, job['suite'], evidence['candidate'],
                        evidence['evidence_sha256'], note, canonical(job).decode(),
                        canonical(record).decode(), tag,
                        note_tag(key, scope, job['nonce'], note, evidence['evidence_sha256'])))
            db.commit()
        except BaseException:
            db.rollback()
            raise
    return {'stored': True, 'candidate': evidence['candidate'], 'qualified': False}


def recall(path, scope, suite, query, key, *, limit=5):
    """Search up to 1000 recent matching-scope/suite notes; recheck signed evidence."""
    require_sha(scope)
    require_sha(suite)
    if not isinstance(query, str) or len(query.encode('utf-8')) > 4096 or not terms(query):
        raise ValueError('invalid query')
    if type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError('invalid result limit')
    if not isinstance(key, bytes) or len(key) < 32:
        raise ValueError('verifier key too short')
    words = terms(query)
    hits = []
    with closing(connect(path)) as db:
        rows = db.execute('SELECT nonce,candidate,evidence,note,job_json,record_json,tag,note_tag '
                          'FROM verified_notes WHERE scope=? AND suite=? ORDER BY rowid DESC LIMIT 1000',
                          (scope, suite))
        for nonce, candidate, evidence, note, j, r, tag, signature in rows:
            if not hmac.compare_digest(signature, note_tag(key, scope, nonce, note, evidence)):
                raise ValueError('stored note authentication failed')
            score = len(words & terms(note))
            if not score:
                continue
            job, record = json.loads(j), json.loads(r)
            verified = verify_evidence(job, record, tag, key, set())
            if (not verified['passed'] or job['nonce'] != nonce or job['suite'] != suite
                    or verified['candidate'] != candidate or verified['evidence_sha256'] != evidence):
                raise ValueError('stored evidence mismatch')
            hits.append({'candidate': candidate, 'evidence_sha256': evidence,
                         'note': note, 'score': score, 'revalidation_required': True})
    return sorted(hits, key=lambda h: -h['score'])[:limit]
