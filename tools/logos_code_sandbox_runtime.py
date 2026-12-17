"""Rootless Podman launch planner and preflight; never executes candidate code."""
import os
import shutil
import sys
import json
import subprocess
from logos_code_execution_policy import validate_job


def check_host(info):
    host = info.get('host', {})
    security = host.get('security', {})
    if security.get('rootless') is not True:
        raise ValueError('rootless Podman required')
    if host.get('cgroupVersion') != 'v2':
        raise ValueError('cgroup v2 required')
    if not {'cpu', 'memory', 'pids'} <= set(host.get('cgroupControllers', [])):
        raise ValueError('required cgroup controllers unavailable')
    if security.get('seccompEnabled') is not True:
        raise ValueError('seccomp required')
    if security.get('apparmorEnabled') is not True and security.get('selinuxEnabled') is not True:
        raise ValueError('mandatory access control required')


def probe():
    if sys.platform != 'linux' or not hasattr(os, 'geteuid') or os.geteuid() == 0:
        return {'available': False, 'reason': 'unprivileged Linux account required'}
    binary = shutil.which('podman')
    if not binary:
        return {'available': False, 'reason': 'Podman unavailable'}
    try:
        raw = subprocess.run([binary, '--remote=false', 'info', '--format', 'json'],
                             check=True, capture_output=True, timeout=10)
        check_host(json.loads(raw.stdout))
    except (OSError, ValueError, TypeError, AttributeError, subprocess.SubprocessError):
        return {'available': False, 'reason': 'runtime preflight failed'}
    return {'available': True, 'binary': binary, 'isolation_verified': False}


def smoke_plan(job, approved_images, host_info):
    """Plan a fixed /bin/true smoke test only; no candidate, shell or mounts.

    approved_images and host_info must be supplied by the trusted operator.
    The result is not proof of isolation and must not be used as test evidence.
    """
    validate_job(job)
    check_host(host_info)
    if job['image'] not in approved_images:
        raise ValueError('image not approved by operator')
    return ['podman', '--remote=false', 'run', '--rm', '--pull=never',
            '--network=none', '--user=65534:65534', '--userns=nomap',
            '--pid=private', '--ipc=private', '--uts=private',
            '--cgroupns=private', '--cap-drop=ALL', '--security-opt=no-new-privileges',
            '--read-only', '--read-only-tmpfs=false', '--image-volume=ignore',
            '--tmpfs=/tmp:rw,noexec,nosuid,nodev,size=32m,mode=1777',
            '--memory=256m', '--memory-swap=256m', '--cpus=1', '--pids-limit=32',
            '--timeout=30', '--http-proxy=false', '--unsetenv-all', '--log-driver=none',
            '--no-hosts', '--entrypoint=/bin/true', job['image']]
