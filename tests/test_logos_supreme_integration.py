import hashlib
import hmac
import json
import pytest
from logos_supreme_integration import CodingSession
from logos_code_execution_policy import canonical, sha

KEY = b'k'*32


def session():
    return CodingSession({'a.py':'x=1', 'private.txt':'secret'}, 'fix x', ['a.py'],
                         ['a.py'], 'b'*64, 'local/test@sha256:'+'c'*64, KEY)


def backend(content=None):
    def run(text):
        p=json.loads(text)
        assert 'secret' not in text and 'private.txt' not in text
        edits=[] if content is None else [{'path':'a.py','expected_sha256':p['writable']['a.py'],'content':content}]
        return json.dumps({'role':p['role'],'base_sha256':p['base_sha256'],'notes':'proposal','edits':edits})
    return run


def candidate():
    s=session(); s.model_step(backend()); s.model_step(backend('x=2')); return s


def evidence(job, passed=True):
    r={'job_sha256':sha(job),'isolation_verified':True,'passed':passed,'tests':2,'result_sha256':'d'*64}
    return r,hmac.new(KEY,canonical(r),hashlib.sha256).hexdigest()


def test_workflow():
    s=candidate(); assert s.status()['stage']=='TESTER'
    s.accept_test(*evidence(s.test_job()))
    s.model_step(backend()); s.model_step(backend())
    s.operator_review(s.status()['candidate'], approved=True)
    assert s.status()['stage']=='REVIEWED' and not s.status()['ready_for_release']


def test_optimization_retests():
    s=candidate(); s.accept_test(*evidence(s.test_job()))
    s.model_step(backend('x=3')); assert s.status()['stage']=='TESTER'
    s.accept_test(*evidence(s.test_job())); s.model_step(backend()); s.model_step(backend())
    s.operator_review(s.status()['candidate'], approved=True)
    assert s.status()['stage']=='REVIEWED'


def test_failure_retries():
    s=candidate(); s.accept_test(*evidence(s.test_job(),False))
    assert s.status()['stage']=='DEBUGGER'
    s.model_step(backend('x=3')); assert s.status()['stage']=='TESTER'


def test_static_rejected():
    s=session(); s.model_step(backend())
    r=s.model_step(backend('return 1'))
    assert not r['accepted'] and s.files()['a.py']=='x=1' and s.status()['stage']=='CODER'


def test_unauthorized_stage():
    s=candidate()
    with pytest.raises(ValueError): s.model_step(backend())
    with pytest.raises(ValueError): session().test_job()


def test_wrong_evidence():
    s=candidate(); job=s.test_job(); r,t=evidence(job); r['tests']=5
    with pytest.raises(ValueError): s.accept_test(r,t)
    assert s.status()['test_pending']
    s.accept_test(*evidence(job))


def test_pending_copy_and_replay():
    s=candidate(); job=s.test_job(); ev=evidence(job); job['candidate']='0'*64
    with pytest.raises(ValueError): s.test_job()
    s.accept_test(*ev)
    with pytest.raises(ValueError): s.accept_test(*ev)


def test_noop_and_copy():
    s=session(); s.model_step(backend()); assert not s.model_step(backend())['accepted']
    files=s.files(); files['a.py']='changed'; assert s.files()['a.py']=='x=1'


def test_scope():
    with pytest.raises(ValueError): CodingSession({'a.py':''},'fix',[],['a.py'],'b'*64,'local/test@sha256:'+'c'*64, KEY)


def test_rejected_calls_count():
    s=session(); s.model_step(backend())
    for _ in range(23):
        assert not s.model_step(backend())['accepted']
    with pytest.raises(ValueError): s.model_step(backend('x=2'))
    assert s.status()['model_calls']==24


def test_wrong_signer():
    s=candidate(); job=s.test_job(); r,_=evidence(job)
    tag=hmac.new(b'z'*32,canonical(r),hashlib.sha256).hexdigest()
    with pytest.raises(ValueError): s.accept_test(r,tag)
    assert s.status()['test_pending']


def awaiting_review():
    s=candidate(); s.accept_test(*evidence(s.test_job()))
    s.model_step(backend()); s.model_step(backend()); return s


def test_review_requires_operator():
    s=awaiting_review()
    assert s.status()['stage']=='REVIEWER' and s.status()['review_pending']
    with pytest.raises(ValueError): s.model_step(backend())
    with pytest.raises(ValueError): s.operator_review('0'*64, approved=True)
    assert s.status()['review_pending']
    s.operator_review(s.status()['candidate'], approved=True)
    assert s.status()['stage']=='REVIEWED' and not s.status()['ready_for_release']
    with pytest.raises(ValueError): s.operator_review(s.status()['candidate'], approved=True)


def test_operator_rejects_review():
    s=awaiting_review()
    with pytest.raises(ValueError): s.operator_review(s.status()['candidate'], approved=1)
    s.operator_review(s.status()['candidate'], approved=False)
    assert s.status()['stage']=='REVIEWER' and not s.status()['review_pending']
    s.model_step(backend()); assert s.status()['review_pending']


def test_reentrant_backend_refused():
    s=session()
    def recursive(text):
        with pytest.raises(ValueError): s.model_step(backend())
        return backend()(text)
    assert s.model_step(recursive)['accepted']
    assert s.status()['stage']=='CODER' and s.status()['model_calls']==1


def test_backend_exception_releases_guard():
    s=session()
    def broken(text): raise RuntimeError('backend failed')
    with pytest.raises(RuntimeError): s.model_step(broken)
    assert s.model_step(backend())['accepted']
    assert s.status()['model_calls']==2
