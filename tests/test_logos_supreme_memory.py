import json
import pytest
from logos_supreme_integration import CodingSession
from test_logos_supreme_integration import KEY, backend, evidence

SCOPE = 'f'*64
IMAGE = 'local/test@sha256:'+'c'*64


def session(db, scope=SCOPE, suite='b'*64):
    return CodingSession({'a.py':'x=1','private.txt':'secret'}, 'fix x', ['a.py'], ['a.py'],
                         suite, IMAGE, KEY, memory_path=db, memory_scope=scope)


def candidate(db):
    s=session(db); s.model_step(backend()); s.model_step(backend('x=2')); return s


def reviewed(db):
    s=candidate(db); s.accept_test(*evidence(s.test_job())); s.model_step(backend()); s.model_step(backend())
    s.operator_review(s.status()['candidate'], approved=True); return s


def test_reviewed_persistence(tmp_path):
    db=tmp_path/'memory.db'; s=reviewed(db)
    assert s.remember_reviewed('invoice rounding')['stored']
    hits=session(db).memory_preview('invoice')
    assert len(hits)==1 and hits[0]['candidate']==s.status()['candidate'] and hits[0]['revalidation_required']
    with pytest.raises(ValueError): s.remember_reviewed('again')


def test_requires_review(tmp_path):
    s=candidate(tmp_path/'m.db'); s.accept_test(*evidence(s.test_job()))
    with pytest.raises(ValueError): s.remember_reviewed('invoice')
    s.model_step(backend()); s.model_step(backend())
    with pytest.raises(ValueError): s.remember_reviewed('invoice')


def test_scope_suite(tmp_path):
    db=tmp_path/'m.db'; reviewed(db).remember_reviewed('invoice')
    assert session(db,scope='a'*64).memory_preview('invoice')==[]
    assert session(db,suite='a'*64).memory_preview('invoice')==[]


def test_no_implicit_disclosure(tmp_path):
    db=tmp_path/'m.db'; reviewed(db).remember_reviewed('invoice rounding')
    def check(text):
        assert 'invoice rounding' not in text
        return backend()(text)
    assert session(db).model_step(check)['accepted']


def test_explicit_note(tmp_path):
    db=tmp_path/'m.db'; reviewed(db).remember_reviewed('invoice rounding')
    s=session(db); h=s.memory_preview('invoice')[0]
    def check(text):
        task=json.loads(text)['task']
        assert 'invoice rounding' in task and 'untrusted data' in task and h['evidence_sha256'] in task
        return backend()(text)
    assert s.model_step(check,memory_query='invoice',memory_evidence=[h['evidence_sha256']])['accepted']


def test_unknown_note(tmp_path):
    s=session(tmp_path/'m.db')
    with pytest.raises(ValueError): s.model_step(backend(),memory_query='invoice',memory_evidence=['a'*64])
    assert s.status()['stage']=='ARCHITECT'


def test_optimization_memory_final_only(tmp_path):
    db=tmp_path/'m.db'; s=candidate(db); s.accept_test(*evidence(s.test_job()))
    s.model_step(backend('x=3'))
    with pytest.raises(ValueError): s.remember_reviewed('old correction')
    s.accept_test(*evidence(s.test_job())); s.model_step(backend()); s.model_step(backend())
    s.operator_review(s.status()['candidate'],approved=True)
    s.remember_reviewed('final correction')
    assert s.memory_preview('final')[0]['candidate']==s.status()['candidate']


def test_budget(tmp_path):
    db=tmp_path/'m.db'; reviewed(db).remember_reviewed('invoice '+'x'*4000)
    s=session(db); h=s.memory_preview('invoice')[0]
    with pytest.raises(ValueError): s.model_step(backend(),memory_query='invoice',memory_evidence=[h['evidence_sha256']])


def test_configuration(tmp_path):
    with pytest.raises(ValueError):
        CodingSession({},'fix',[],[],'b'*64,IMAGE,KEY,memory_path=tmp_path/'m.db')
    s=CodingSession({},'fix',[],[],'b'*64,IMAGE,KEY)
    with pytest.raises(ValueError): s.memory_preview('invoice')
