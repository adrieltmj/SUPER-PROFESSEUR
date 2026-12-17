import hashlib
import hmac
import pytest
from logos_code_execution_policy import sha
from logos_supreme_execution import CHECKS, signing_message
from logos_supreme_integration import CodingSession
from test_logos_supreme_integration import KEY, backend, evidence

AUDITOR = b'a'*32
RUNTIME = 'f'*64
IMAGE = 'local/test@sha256:'+'c'*64


def session(**kwargs):
    return CodingSession({'a.py':'x=1'}, 'fix x', ['a.py'], ['a.py'], 'b'*64,
                         IMAGE, KEY, **kwargs)


def strict():
    s = session(isolation_auditor_key=AUDITOR, runtime_sha256=RUNTIME)
    s.model_step(backend()); s.model_step(backend('x=2'))
    return s


def report(job, record):
    return {'job_sha256': sha(job), 'record_sha256': sha(record),
            'runtime_sha256': RUNTIME, 'checks': dict.fromkeys(CHECKS, True)}


def sign(r, key=AUDITOR):
    return hmac.new(key, signing_message(r), hashlib.sha256).hexdigest()


def accept(s, job, passed=True):
    r, t = evidence(job, passed); a = report(job, r)
    return s.accept_test(r, t, isolation_report=a, isolation_tag=sign(a))


def test_dual_attestation():
    s = strict(); job = s.test_job(); r = accept(s, job)
    assert r['stage'] == 'OPTIMIZER' and r['execution_mode'] == 'dual_attestation'
    assert r['isolation_attestation_sha256'] and not r['ready_for_release']


def test_missing_attestation():
    s = strict(); job = s.test_job()
    with pytest.raises(ValueError): s.accept_test(*evidence(job))
    assert s.status()['test_pending'] and s.status()['isolation_attestation_sha256'] is None
    accept(s, job)


@pytest.mark.parametrize('fault', ['job', 'result', 'runtime', 'missing', 'false', 'integer', 'wrong_key'])
def test_invalid_attestation(fault):
    s = strict(); job = s.test_job(); r,t = evidence(job); a = report(job,r)
    if fault == 'job': a['job_sha256'] = '0'*64
    if fault == 'result': a['record_sha256'] = '0'*64
    if fault == 'runtime': a['runtime_sha256'] = '0'*64
    if fault == 'missing': del a['checks']['no_network']
    if fault == 'false': a['checks']['no_network'] = False
    if fault == 'integer': a['checks']['no_network'] = 1
    with pytest.raises(ValueError):
        s.accept_test(r,t,isolation_report=a,isolation_tag=sign(a, KEY if fault=='wrong_key' else AUDITOR))
    assert s.status()['test_pending']
    accept(s,job)


def test_mutation_retests():
    s = strict(); accept(s,s.test_job()); s.model_step(backend('x=3'))
    assert s.status()['stage']=='TESTER' and s.status()['isolation_attestation_sha256'] is None
    accept(s,s.test_job())


def test_failure_still_debugs():
    s = strict(); r=accept(s,s.test_job(),False)
    assert r['stage']=='DEBUGGER' and r['retries']==1


def test_key_and_legacy():
    with pytest.raises(ValueError): session(isolation_auditor_key=KEY,runtime_sha256=RUNTIME)
    with pytest.raises(ValueError): session(isolation_auditor_key=AUDITOR)
    assert session().status()['execution_mode']=='legacy_evidence'
