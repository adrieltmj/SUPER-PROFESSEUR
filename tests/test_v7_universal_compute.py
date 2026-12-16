import json
import subprocess
import sys
from types import SimpleNamespace as NS
import pytest
from super_professeur import sapiens_v7_universal_compute as u
from super_professeur.sapiens_cpu import MODELS
from super_professeur.sapiens_v7_transport_worker import WorkerFailure

GIB=1024**3


def payload(backend='auto',fallback=False):
    return {'cpu':{'model':MODELS[0],'revision':'a'*40,'instruction':'fixture','max_output_tokens':12},
            'device':0,'allow_cpu_fallback':fallback,'backend':backend}


def result(p):
    return {'text':'ok','provider':p['model']+'@'+p['revision']}


def test_hip_cuda_distinction(monkeypatch):
    t=NS(version=NS(hip='fixture',cuda=None),cuda=NS(is_available=lambda:True,device_count=lambda:1,mem_get_info=lambda d:(8*GIB,8*GIB)))
    monkeypatch.setitem(sys.modules,'torch',t)
    assert u.probe('rocm',0,MODELS[0])==('cuda:0',t)
    with pytest.raises(u.AcceleratorUnavailable):u.probe('cuda',0,MODELS[0])
    t.version=NS(hip=None,cuda='fixture')
    assert u.probe('cuda',0,MODELS[0])==('cuda:0',t)
    with pytest.raises(u.AcceleratorUnavailable):u.probe('rocm',0,MODELS[0])


def test_mps_unified_budget(monkeypatch):
    t=NS(backends=NS(mps=NS(is_available=lambda:True)),mps=NS(recommended_max_memory=lambda:8*GIB,driver_allocated_memory=lambda:2*GIB))
    monkeypatch.setitem(sys.modules,'torch',t)
    monkeypatch.setattr(u,'available_ram',lambda:8*GIB)
    assert u.probe('mps',0,MODELS[0])==('mps',t)
    with pytest.raises(u.AcceleratorUnavailable):u.probe('mps',1,MODELS[0])
    for ram in (None,GIB):
        monkeypatch.setattr(u,'available_ram',lambda:ram)
        with pytest.raises(u.AcceleratorUnavailable):u.probe('mps',0,MODELS[0])


def test_auto_and_no_retry_after_allocation():
    calls=[]
    def inspect(backend,*args):
        calls.append(backend)
        if backend=='cuda':raise u.AcceleratorUnavailable('fixture')
        return 'cuda:0','runtime'
    p=payload(fallback=True)
    def gpu(p,r,target,t):
        assert (target,t)==('cuda:0','runtime');return result(p)
    r=u.execute(p,preflight=lambda n:None,inspect=inspect,gpu=gpu,cpu=lambda *a:pytest.fail('retry'))
    assert r['backend']=='rocm' and calls==['cuda','rocm'] and u.check_report(r,p)==r
    def fail(*args):raise RuntimeError('allocation failed')
    with pytest.raises(RuntimeError):u.execute(p,preflight=lambda n:None,inspect=inspect,gpu=fail,cpu=lambda *a:pytest.fail('retry'))


def test_android_is_not_an_accelerator():
    def inspect(*a):pytest.fail('unsupported mobile probe')
    with pytest.raises(u.AcceleratorUnavailable):u.execute(payload('android'),preflight=lambda n:None,inspect=inspect)
    p=payload('android',True)
    r=u.execute(p,preflight=lambda n:None,inspect=inspect,cpu=lambda p,r:result(p))
    assert r['backend']=='cpu' and r['fallback'] and u.check_report(r,p)==r
    with pytest.raises(WorkerFailure):u.check_report(r,payload('android'))
    with pytest.raises(WorkerFailure):u.check_report({**r,'backend':'mps','fallback':False},p)


def test_explicit_authorization_and_protocol(monkeypatch):
    p=payload('mps')
    with pytest.raises(WorkerFailure):u.run_experiment(p)
    with pytest.raises(WorkerFailure):u.validate(payload('vulkan'))
    monkeypatch.setattr(u,'require_cpu_preflight',lambda n:None)
    def invoke(cmd,raw,timeout):
        assert cmd==[sys.executable,'-m','super_professeur.sapiens_v7_universal_compute'] and json.loads(raw)==p and timeout==120
        return json.dumps({'result':result(p['cpu']),'backend':'mps','fallback':False,'hardware_qualified':False}).encode()
    monkeypatch.setattr(u,'_invoke',invoke)
    assert u.run_experiment(p,authorized=True)['backend']=='mps'


def test_real_child_rejects_invalid_without_runtime():
    r=subprocess.run([sys.executable,'-m','super_professeur.sapiens_v7_universal_compute'],input=b'{"secret":"fixture"}',capture_output=True,timeout=5)
    assert r.returncode==2 and not r.stdout and b'fixture' not in r.stderr
