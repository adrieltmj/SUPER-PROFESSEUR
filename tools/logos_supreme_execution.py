"""Verify external isolation attestations; not a sandbox or an evidence signer."""
import hashlib
import hmac
from logos_code_execution_policy import canonical, sha, require_sha, validate_job

CHECKS = (
    'rootless_linux', 'cgroup_limits', 'seccomp_and_mac', 'no_network',
    'no_host_mounts', 'read_only_root', 'unprivileged_user', 'no_capabilities',
    'no_new_privileges', 'bounded_scratch', 'pinned_image', 'candidate_and_suite_verified',
    'timeout_enforced', 'output_limit_enforced', 'external_verdict', 'cleanup_verified',
)


def signing_message(report):
    return b'logos-isolation-audit-v1\0' + canonical(report)


def verify_attestation(job, record, report, tag, key, runtime):
    """Require all controls from a separate trusted auditor for this exact result.

    The auditor must measure real enforcement and inspect the external test harness.
    Authentication of assertions alone does not establish that isolation occurred.
    """
    validate_job(job)
    require_sha(runtime)
    require_sha(tag)
    if not isinstance(key, bytes) or len(key) < 32:
        raise ValueError('invalid isolation auditor key')
    if not isinstance(report, dict) or set(report) != {'job_sha256', 'record_sha256', 'runtime_sha256', 'checks'}:
        raise ValueError('invalid isolation attestation schema')
    if (report['job_sha256'] != sha(job) or report['record_sha256'] != sha(record)
            or report['runtime_sha256'] != runtime):
        raise ValueError('isolation attestation scope mismatch')
    checks = report['checks']
    if not isinstance(checks, dict) or set(checks) != set(CHECKS) or any(v is not True for v in checks.values()):
        raise ValueError('incomplete isolation controls')
    expected = hmac.new(key, signing_message(report), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, tag):
        raise ValueError('unauthenticated isolation attestation')
    return sha(report)
