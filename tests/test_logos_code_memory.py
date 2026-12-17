import hashlib
import hmac
import sqlite3
import pytest
from logos_code_execution_policy import make_job, sha, canonical
from logos_code_memory import remember, recall

KEY = b'k' * 32
SCOPE, SUITE = 'a'*64, 'b'*64


def evidence(passed=True):
    job = make_job('c'*64, SUITE, 'local/test@sha256:'+'d'*64)
    record = {'job_sha256': sha(job), 'isolation_verified': True, 'passed': passed,
              'tests': 2, 'result_sha256': 'e'*64}
    tag = hmac.new(KEY, canonical(record), hashlib.sha256).hexdigest()
    return job, record, tag


def store(db, note='fix invoice rounding', scope=SCOPE):
    return remember(db, scope, note, *evidence(), KEY)


def test_persistent(tmp_path):
    db = tmp_path/'memory.db'
    assert store(db)['stored']
    hits = recall(db, SCOPE, SUITE, 'invoice rounding', KEY)
    assert len(hits) == 1 and hits[0]['score'] == 2 and hits[0]['revalidation_required']


def test_scope_and_suite(tmp_path):
    db = tmp_path/'memory.db'; store(db)
    assert not recall(db, 'f'*64, SUITE, 'invoice', KEY)
    assert not recall(db, SCOPE, 'f'*64, 'invoice', KEY)


def test_failed(tmp_path):
    db = tmp_path/'memory.db'
    with pytest.raises(ValueError): remember(db, SCOPE, 'invoice', *evidence(False), KEY)
    assert not recall(db, SCOPE, SUITE, 'invoice', KEY)


def test_replay_persistent(tmp_path):
    db = tmp_path/'memory.db'; args = evidence()
    remember(db, SCOPE, 'invoice', *args, KEY)
    with pytest.raises(ValueError): remember(db, 'f'*64, 'other', *args, KEY)


def test_bad_signature(tmp_path):
    db = tmp_path/'memory.db'; j,r,t = evidence(); r['tests'] = 3
    with pytest.raises(ValueError): remember(db, SCOPE, 'invoice', j,r,t,KEY)


def test_tampered_evidence(tmp_path):
    db = tmp_path/'memory.db'; store(db)
    with sqlite3.connect(db) as c: c.execute("UPDATE verified_notes SET tag=?", ('0'*64,))
    with pytest.raises(ValueError): recall(db, SCOPE, SUITE, 'invoice', KEY)


def test_tampered_candidate(tmp_path):
    db = tmp_path/'memory.db'; store(db)
    with sqlite3.connect(db) as c: c.execute("UPDATE verified_notes SET candidate=?", ('0'*64,))
    with pytest.raises(ValueError): recall(db, SCOPE, SUITE, 'invoice', KEY)


def test_ranking(tmp_path):
    db = tmp_path/'memory.db'; store(db, 'invoice rounding'); store(db, 'invoice')
    assert recall(db, SCOPE, SUITE, 'invoice rounding', KEY, limit=1)[0]['score'] == 2
    assert not recall(db, SCOPE, SUITE, 'unmatched', KEY)


@pytest.mark.parametrize('note', ['', ' ', 'é'*2049])
def test_note_limits(tmp_path, note):
    with pytest.raises(ValueError): store(tmp_path/'memory.db', note)


@pytest.mark.parametrize('limit', [0, 21, True])
def test_limit(tmp_path, limit):
    with pytest.raises(ValueError): recall(tmp_path/'memory.db', SCOPE, SUITE, 'invoice', KEY, limit=limit)


@pytest.mark.parametrize('field,value', [('note','modified invoice'), ('scope','f'*64)])
def test_tampered_note_metadata(tmp_path, field, value):
    db = tmp_path/'memory.db'; store(db)
    with sqlite3.connect(db) as c:
        c.execute(f'UPDATE verified_notes SET {field}=?', (value,))
    with pytest.raises(ValueError):
        recall(db, value if field == 'scope' else SCOPE, SUITE, 'invoice', KEY)
