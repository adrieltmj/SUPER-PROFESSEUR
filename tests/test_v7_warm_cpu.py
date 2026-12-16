import json
import time
import pytest
from super_professeur.sapiens_v7_warm_cpu import WarmCPU
from super_professeur.sapiens_v7_cpu_worker import MODELS
from super_professeur.sapiens_v7_transport_worker import WorkerFailure
from super_professeur.sapiens_v7_titan_host import profile, MIB


def fixture_child(pipe,idle,max_jobs):
    import os
    try:
        for _ in range(max_jobs):
            if not pipe.poll(idle):return
            p=json.loads(pipe.recv_bytes())
            if p['instruction']=='block':time.sleep(10)
            if p['instruction']=='crash':return
            pipe.send_bytes(json.dumps({'text':str(os.getpid()),'provider':p['model']+'@'+p['revision']}).encode())
    finally:pipe.close()


def payload(prompt='test'):
    return {'model':MODELS[0],'revision':'a'*40,'instruction':prompt,'max_output_tokens':12}


def make(**kwargs):
    return WarmCPU(target=fixture_child,preflight=lambda n:None,resources=lambda:profile(4,4096*MIB),**kwargs)


def test_reuse_and_job_limit():
    w=make(max_jobs=2,timeout=5)
    try:
        a=w(payload()).text
        assert w(payload()).text==a and w.process is None
        assert w(payload()).text!=a
    finally:w.close()
    with pytest.raises(WorkerFailure):w(payload())


def test_idle_exit():
    w=make(idle=.2,timeout=5)
    try:
        a=w(payload()).text
        w.process.join(3)
        assert not w.process.is_alive()
        assert w(payload()).text!=a
    finally:w.close()


def test_timeout_crash_and_recovery():
    w=make(timeout=1.5)
    try:
        with pytest.raises(WorkerFailure):w(payload('block'))
        assert w.process is None
        assert w(payload()).text
        with pytest.raises(WorkerFailure):w(payload('crash'))
        assert w.process is None
        assert w(payload()).text
    finally:w.close()


def test_memory_pressure_releases_child():
    w=make(timeout=5)
    try:
        w(payload());w.resources=lambda:profile(1,100*MIB)
        with pytest.raises(WorkerFailure):w(payload())
        assert w.process is None
    finally:w.close()


def test_explicit_cache_configuration(monkeypatch):
    from super_professeur.config import Settings
    for k in ('SP_CPU_WARM_CACHE','SP_QUALIFIED_MANIFEST','SP_QUALIFIED_MANIFEST_SHA256','SP_LOCAL_MODEL','SP_LOCAL_MODEL_FALLBACK'):
        monkeypatch.delenv(k,raising=False)
    assert Settings.from_env().warm_cpu_cache is False
    with pytest.raises(ValueError):Settings(warm_cpu_cache=True)
    monkeypatch.setenv('SP_CPU_WARM_CACHE','1')
    with pytest.raises(ValueError):Settings.from_env()
    monkeypatch.setenv('SP_QUALIFIED_MANIFEST','fixture')
    monkeypatch.setenv('SP_QUALIFIED_MANIFEST_SHA256','a'*64)
    assert Settings.from_env().warm_cpu_cache is True
    monkeypatch.setenv('SP_CPU_WARM_CACHE','yes')
    with pytest.raises(ValueError):Settings.from_env()


def test_warm_thermal_interrupt_and_cooldown(monkeypatch):
    import threading
    from super_professeur import sapiens_v7_warm_cpu as warm
    from super_professeur.sapiens_v7_thermal_guard import ThermalGuard, monitor
    from super_professeur.sapiens_v7_mobile import MobileState
    current=[MobileState(True,50,33,80,False)]
    g=ThermalGuard(lambda:current[0])
    monkeypatch.setattr(warm,'THERMAL_GUARD',g)
    monkeypatch.setattr(warm,'monitor',lambda kill:monitor(kill,g,.02))
    w=make(timeout=5)
    try:
        assert w(payload()).text
        t=threading.Timer(.1,lambda:current.__setitem__(0,MobileState(True,82,33,80,False)))
        t.start()
        try:
            with pytest.raises(WorkerFailure):w(payload('block'))
        finally:t.join()
        assert w.process is None and g.tripped
        current[0]=MobileState(True,50,33,80,False)
        with pytest.raises(WorkerFailure,match='thermal admission'):w(payload())
        assert w.process is None
    finally:w.close()
