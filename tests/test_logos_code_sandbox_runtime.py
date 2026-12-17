import copy
import pytest
from logos_code_execution_policy import make_job
import logos_code_sandbox_runtime as runtime

IMAGE = 'registry/test@sha256:' + 'c'*64
HOST = {'host': {'cgroupVersion': 'v2', 'cgroupControllers': ['cpu', 'memory', 'pids'],
                 'security': {'rootless': True, 'seccompEnabled': True, 'apparmorEnabled': True}}}


def plan(host=HOST, approved=(IMAGE,)):
    return runtime.smoke_plan(make_job('a'*64, 'b'*64, IMAGE), approved, host)


def test_plan():
    args = plan()
    for flag in ('--network=none', '--read-only', '--cap-drop=ALL', '--pull=never',
                 '--user=65534:65534', '--pids-limit=32', '--memory=256m', '--cpus=1',
                 '--timeout=30', '--image-volume=ignore', '--unsetenv-all'):
        assert flag in args
    assert args[-2:] == ['--entrypoint=/bin/true', IMAGE]
    assert not any(a.startswith(('--volume', '--mount', '--privileged')) for a in args)


@pytest.mark.parametrize('field,value', [('rootless',False), ('seccompEnabled',False), ('apparmorEnabled',False)])
def test_security(field,value):
    host = copy.deepcopy(HOST); host['host']['security'][field] = value
    with pytest.raises(ValueError): plan(host)


@pytest.mark.parametrize('field,value', [('cgroupVersion','v1'), ('cgroupControllers',['memory']), ('cgroupControllers',[])])
def test_cgroup(field,value):
    host = copy.deepcopy(HOST); host['host'][field] = value
    with pytest.raises(ValueError): plan(host)


def test_approved():
    with pytest.raises(ValueError): plan(approved=())


def test_tamper():
    job = make_job('a'*64,'b'*64,IMAGE); job['profile']['network']='host'
    with pytest.raises(ValueError): runtime.smoke_plan(job, [IMAGE], HOST)


def test_root_refused(monkeypatch):
    monkeypatch.setattr(runtime.sys, 'platform', 'linux')
    monkeypatch.setattr(runtime.os, 'geteuid', lambda: 0)
    assert not runtime.probe()['available']


def test_missing_binary(monkeypatch):
    monkeypatch.setattr(runtime.sys, 'platform', 'linux')
    monkeypatch.setattr(runtime.os, 'geteuid', lambda: 1000)
    monkeypatch.setattr(runtime.shutil, 'which', lambda _: None)
    assert runtime.probe()['reason']=='Podman unavailable'


def test_preflight_not_isolation(monkeypatch):
    import json
    from types import SimpleNamespace
    monkeypatch.setattr(runtime.sys, 'platform', 'linux')
    monkeypatch.setattr(runtime.os, 'geteuid', lambda: 1000)
    monkeypatch.setattr(runtime.shutil, 'which', lambda _: '/usr/bin/podman')
    monkeypatch.setattr(runtime.subprocess, 'run', lambda *a,**k: SimpleNamespace(stdout=json.dumps(HOST)))
    result = runtime.probe()
    assert result['available'] and not result['isolation_verified']
