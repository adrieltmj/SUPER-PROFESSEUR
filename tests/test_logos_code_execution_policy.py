import hashlib
import hmac
import pytest
from logos_code_execution_policy import make_job, validate_job, verify_evidence, canonical, sha

KEY = b'k'*32


def fixture():
    job = make_job('a'*64, 'b'*64, 'registry/test@sha256:'+'c'*64)
    record = {'job_sha256': sha(job), 'isolation_verified': True, 'passed': True,
              'tests': 3, 'result_sha256': 'd'*64}
    return job, record


def sign(record):
    return hmac.new(KEY, canonical(record), hashlib.sha256).hexdigest()


def test_success_and_replay():
    job, record = fixture(); consumed = set()
    out = verify_evidence(job, record, sign(record), KEY, consumed)
    assert out['passed'] and not out['ready_for_release']
    with pytest.raises(ValueError): verify_evidence(job, record, sign(record), KEY, consumed)


def test_wrong_job():
    job, record = fixture(); other, _ = fixture()
    with pytest.raises(ValueError): verify_evidence(other, record, sign(record), KEY, set())


def test_tampered_result():
    job, record = fixture(); tag = sign(record); record['passed'] = False
    with pytest.raises(ValueError): verify_evidence(job, record, tag, KEY, set())


@pytest.mark.parametrize('field,value', [('network','host'), ('privileged',True), ('host_mounts',['/']), ('uid',0), ('read_only_root',False)])
def test_policy(field,value):
    job, _ = fixture(); job['profile'][field] = value
    with pytest.raises(ValueError): validate_job(job)


@pytest.mark.parametrize('field,value', [('isolation_verified',False), ('tests',0), ('tests',True), ('passed',1)])
def test_invalid_evidence(field,value):
    job, record = fixture(); record[field] = value
    with pytest.raises(ValueError): verify_evidence(job, record, sign(record), KEY, set())


def test_mutable_image():
    with pytest.raises(ValueError): make_job('a'*64,'b'*64,'python:latest')


def test_failed_test_not_release():
    job, record = fixture(); record['passed'] = False
    assert not verify_evidence(job, record, sign(record), KEY, set())['passed']
