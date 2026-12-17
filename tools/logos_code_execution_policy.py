"""Fail-closed job/evidence protocol. Not an executor or an isolation boundary."""
import hashlib
import hmac
import json
import re
import secrets

SHA = re.compile(r'[0-9a-f]{64}')
IMAGE = re.compile(r'[a-z0-9][a-z0-9./:_-]*@sha256:[0-9a-f]{64}')
PROFILE = {'network': 'none', 'host_mounts': [], 'privileged': False,
           'uid': 65534, 'read_only_root': True, 'capabilities': [],
           'no_new_privileges': True, 'memory_mib': 256, 'pids': 32,
           'cpu_count': 1, 'timeout_seconds': 30, 'output_bytes': 65536,
           'scratch_mib': 32}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def sha(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def require_sha(value):
    if not isinstance(value, str) or not SHA.fullmatch(value):
        raise ValueError('invalid digest')


def make_job(candidate, suite, image):
    require_sha(candidate)
    require_sha(suite)
    if not isinstance(image, str) or not IMAGE.fullmatch(image):
        raise ValueError('immutable image digest required')
    return {'candidate': candidate, 'suite': suite, 'image': image,
            'nonce': secrets.token_hex(32), 'profile': json.loads(canonical(PROFILE))}


def validate_job(job):
    if set(job) != {'candidate', 'suite', 'image', 'nonce', 'profile'}:
        raise ValueError('invalid job schema')
    for k in ('candidate', 'suite', 'nonce'):
        require_sha(job[k])
    if not isinstance(job['image'], str) or not IMAGE.fullmatch(job['image']):
        raise ValueError('invalid image')
    if canonical(job['profile']) != canonical(PROFILE):
        raise ValueError('isolation policy mismatch')


def verify_evidence(job, record, tag, key, consumed):
    """Verify a trusted external verifier's HMAC; caller owns key and replay store.

    Never give the key to candidate code. The signer must independently verify
    actual isolation, immutable inputs and real tests. Store consumed nonces
    durably and atomically across processes in production.
    """
    validate_job(job)
    if not isinstance(key, bytes) or len(key) < 32:
        raise ValueError('verifier key too short')
    require_sha(tag)
    expected = hmac.new(key, canonical(record), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, tag):
        raise ValueError('unauthenticated evidence')
    if set(record) != {'job_sha256', 'isolation_verified', 'passed', 'tests', 'result_sha256'}:
        raise ValueError('invalid evidence schema')
    if record['job_sha256'] != sha(job) or job['nonce'] in consumed:
        raise ValueError('wrong job or replay')
    require_sha(record['result_sha256'])
    if record['isolation_verified'] is not True or type(record['passed']) is not bool:
        raise ValueError('unverified isolation or result')
    if type(record['tests']) is not int or not 1 <= record['tests'] <= 10000:
        raise ValueError('no valid test count')
    consumed.add(job['nonce'])
    return {'candidate': job['candidate'], 'evidence_sha256': sha(record),
            'passed': record['passed'], 'ready_for_release': False}
