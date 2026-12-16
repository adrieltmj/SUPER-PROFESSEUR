import json
import subprocess
import sys
import pytest
from super_professeur import sapiens_v7_accelerator as a
from super_professeur.sapiens_cpu import MODELS
from super_professeur.sapiens_v7_transport_worker import WorkerFailure


def payload(fallback=False):
    return {'cpu':{'model':MODELS[0],'revision':'a'*40,'instruction':'fixture','max_output_tokens':12},
            'device':0,'allow_cpu_fallback':fallback}


def result(p):
    return {'text':'ok','provider':p['model']+'@'+p['revision']}


def unavailable(*args):
    raise a.AcceleratorUnavailable('fixture')


def test_explicit_authorization_and_validation():
    with pytest.raises(WorkerFailure,match='authorization'):a.run_experiment(payload())
    for patch in [{'device':True},{'device':64},{'allow_cpu_fallback':1},{'url':'remote'}]:
        with pytest.raises(WorkerFailure):a.validate({**payload(),**patch})


def test_gpu_path_and_identity():
    calls=[]
    def gpu(p,r,d,t):
        assert (r.max_output_tokens,d,t)==(12,0,'fake-runtime')
        calls.append('gpu');return result(p)
    p=payload(True)
    r=a.execute(p,preflight=lambda n:calls.append('host'),probe=lambda *x:'fake-runtime',gpu=gpu,cpu=lambda *x:pytest.fail('fallback'))
    assert calls==['host','gpu'] and r['backend']=='cuda' and not r['hardware_qualified']
    assert a.check_report(r,p)==r
    r['result']['provider']='other'
    with pytest.raises(WorkerFailure):a.check_report(r,p)


def test_fallback_only_before_allocation():
    calls=[]
    def cpu(p,r):calls.append('cpu');return result(p)
    with pytest.raises(a.AcceleratorUnavailable):a.execute(payload(),preflight=lambda n:None,probe=unavailable,cpu=cpu)
    assert not calls
    p=payload(True)
    r=a.execute(p,preflight=lambda n:calls.append('host'),probe=unavailable,cpu=cpu)
    assert r['fallback'] and r['backend']=='cpu' and calls==['host','host','cpu']
    with pytest.raises(WorkerFailure):a.check_report(r,payload())
    def broken(*x):raise RuntimeError('allocation or generation failed')
    with pytest.raises(RuntimeError):a.execute(p,preflight=lambda n:None,probe=lambda *x:None,gpu=broken,cpu=lambda *x:pytest.fail('unsafe retry'))
    with pytest.raises(RuntimeError):a.execute(p,preflight=broken,probe=lambda *x:pytest.fail('unsafe probe'))


def test_parent_protocol(monkeypatch):
    p=payload()
    monkeypatch.setattr(a,'require_cpu_preflight',lambda n:None)
    def invoke(cmd,raw,timeout):
        assert cmd==[sys.executable,'-m','super_professeur.sapiens_v7_accelerator'] and json.loads(raw)==p and timeout==120
        return json.dumps({'result':result(p['cpu']),'backend':'cuda','fallback':False,'hardware_qualified':False}).encode()
    monkeypatch.setattr(a,'_invoke',invoke)
    assert a.run_experiment(p,authorized=True)['backend']=='cuda'


def test_real_child_rejects_before_runtime_import():
    r=subprocess.run([sys.executable,'-m','super_professeur.sapiens_v7_accelerator'],input=b'{"secret":"fixture"}',capture_output=True,timeout=5)
    assert r.returncode==2 and not r.stdout and b'fixture' not in r.stderr


def test_cuda_probe_simulated_driver(monkeypatch):
    from types import SimpleNamespace
    gib=1024**3
    cuda=SimpleNamespace(is_available=lambda:True,device_count=lambda:2,mem_get_info=lambda d:(8*gib,8*gib))
    torch=SimpleNamespace(version=SimpleNamespace(cuda='fixture'),cuda=cuda)
    monkeypatch.setitem(sys.modules,'torch',torch)
    assert a.probe_cuda(1,MODELS[0]) is torch
    with pytest.raises(a.AcceleratorUnavailable):a.probe_cuda(2,MODELS[0])
    cuda.mem_get_info=lambda d:(gib,8*gib)
    with pytest.raises(a.AcceleratorUnavailable):a.probe_cuda(0,MODELS[0])
    torch.version.cuda=None
    with pytest.raises(a.AcceleratorUnavailable):a.probe_cuda(0,MODELS[0])
