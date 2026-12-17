import hashlib
import hmac
import pytest
from logos_code_execution_policy import sha, canonical
from logos_code_learning import review_message
from test_logos_supreme_memory import candidate, reviewed
from test_logos_supreme_integration import KEY, backend, evidence

REVIEW = b'r'*32


def repaired(db, count=2):
    s = candidate(db)
    s.accept_test(*evidence(s.test_job(), False))
    s.model_step(backend('x=3'))
    r, _ = evidence(s.test_job())
    r['tests'] = count
    s.accept_test(r, hmac.new(KEY, canonical(r), hashlib.sha256).hexdigest())
    s.model_step(backend()); s.model_step(backend())
    s.operator_review(s.status()['candidate'], approved=True)
    return s


def sign(s):
    row = s.learning_example('repair', 'fix x', 'set x=3')
    return hmac.new(REVIEW, review_message(row), hashlib.sha256).hexdigest()


def run(s, tag, prompts=(), families=(), answer='set x=3', key=REVIEW):
    return s.quarantine_reviewed('repair', 'fix x', answer, tag, key, prompts, families)


def test_full_repair(tmp_path):
    s = repaired(tmp_path/'m.db'); r = run(s, sign(s))
    assert r['examples'][0]['status'] == 'pending_review'
    assert r['examples'][0]['candidate'] == s.status()['candidate']
    assert not r['training_authorized'] and not r['corpus_modified']


def test_no_failure(tmp_path):
    with pytest.raises(ValueError): sign(reviewed(tmp_path/'m.db'))


def test_no_review(tmp_path):
    s = candidate(tmp_path/'m.db'); s.accept_test(*evidence(s.test_job(), False))
    s.model_step(backend('x=3')); s.accept_test(*evidence(s.test_job()))
    with pytest.raises(ValueError): sign(s)


def test_tampered_answer(tmp_path):
    s = repaired(tmp_path/'m.db')
    with pytest.raises(ValueError): run(s, sign(s), answer='different')


def test_protected(tmp_path):
    s = repaired(tmp_path/'m.db'); tag = sign(s)
    assert run(s, tag, prompts=[sha('fix x')])['examples'][0]['status'] == 'blocked'
    assert run(s, tag, families=['repair'])['examples'][0]['status'] == 'blocked'


def test_distinct_keys(tmp_path):
    s = repaired(tmp_path/'m.db')
    with pytest.raises(ValueError): run(s, sign(s), key=KEY)


def test_evidence_copy(tmp_path):
    s = repaired(tmp_path/'m.db'); row = s.learning_example('repair', 'fix x', 'set x=3')
    row['before']['record']['passed'] = True
    assert not s.learning_example('repair', 'fix x', 'set x=3')['before']['record']['passed']
    assert run(s, sign(s))['examples'][0]['status'] == 'pending_review'


def test_different_test_count(tmp_path):
    with pytest.raises(ValueError): sign(repaired(tmp_path/'m.db', count=3))


def test_latest_failure(tmp_path):
    s = candidate(tmp_path/'m.db'); s.accept_test(*evidence(s.test_job(), False))
    s.model_step(backend('x=3')); latest = s.test_job(); s.accept_test(*evidence(latest, False))
    s.model_step(backend('x=4')); s.accept_test(*evidence(s.test_job()))
    s.model_step(backend()); s.model_step(backend()); s.operator_review(s.status()['candidate'], approved=True)
    assert s.learning_example('repair', 'fix x', 'set x=4')['before']['job'] == latest
