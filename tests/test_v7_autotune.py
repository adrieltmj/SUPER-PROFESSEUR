import asyncio
import threading
import time
import pytest
from super_professeur.sapiens_v7_autotune import AdaptiveAdmission
from super_professeur.sapiens_v7_compute_gate import ComputeGate, ComputeBusy
from super_professeur.sapiens_v7_titan_host import profile, MIB


def test_ceiling_and_clean_recovery():
    now=[0]; t=AdaptiveAdmission(lambda:now[0])
    assert [t.capacity(i) for i in (0,1,2)]==[0,1,1]
    for _ in range(3):t.success(t.begin(2))
    assert t.capacity(2)==2
    ticket=t.begin(2);t.pressure();t.success(ticket)
    assert t.capacity(2)==1 and t.clean==0
    now[0]=29;t.success(t.begin(2));assert t.clean==0
    now[0]=30
    for _ in range(3):t.success(t.begin(2))
    assert t.capacity(2)==2 and not t.snapshot()['cooldown_active']


def test_hardware_drop_resets_and_pressure_extends():
    now=[0];t=AdaptiveAdmission(lambda:now[0])
    for _ in range(3):t.success(t.begin(2))
    t.begin(1);assert t.capacity(2)==1 and t.clean==0
    t.pressure();now[0]=20;t.pressure();now[0]=40
    t.success(t.begin(2));assert t.clean==0
    now[0]=50;t.success(t.begin(2));assert t.clean==1


def drain(g):
    end=time.monotonic()+2
    while g.metrics()['active'] and time.monotonic()<end:time.sleep(.002)
    assert g.metrics()['active']==0


def test_gate_promotes_then_refuses_after_failure():
    now=[0];g=ComputeGate(lambda:profile(8,8192*MIB),tuner=AdaptiveAdmission(lambda:now[0]))
    release=threading.Event()
    try:
        assert g.snapshot()['capacity']==1
        for _ in range(3):g.submit(lambda:None).result(2);drain(g)
        assert g.snapshot()['capacity']==2
        def fail():raise ValueError('fixture')
        with pytest.raises(ValueError):g.submit(fail).result(2)
        drain(g);assert g.snapshot()['capacity']==1 and g.tuning()['cooldown_active']
        a=g.submit(release.wait,2)
        with pytest.raises(ComputeBusy):g.submit(lambda:None)
        release.set();a.result(2);drain(g)
        assert g.tuning()['clean_completions']==0
    finally:release.set();g.close()


def test_await_deadline_does_not_promote_late_completion():
    now=[0];g=ComputeGate(lambda:profile(8,8192*MIB),tuner=AdaptiveAdmission(lambda:now[0]))
    entered=threading.Event();release=threading.Event()
    def work():entered.set();release.wait(2)
    try:
        with pytest.raises(TimeoutError):asyncio.run(g.run(work,timeout=.05))
        assert entered.is_set() and g.metrics()['active']==1
        now[0]=40;release.set();drain(g)
        assert g.tuning()['clean_completions']==0 and g.snapshot()['capacity']==1
        for _ in range(3):g.submit(lambda:None).result(2);drain(g)
        assert g.snapshot()['capacity']==2
    finally:release.set();g.close()


def test_no_override_of_memory_or_exclusive_admission():
    p=[profile(8,8192*MIB)];g=ComputeGate(lambda:p[0],tuner=AdaptiveAdmission())
    release=threading.Event()
    try:
        for _ in range(3):g.submit(lambda:None).result(2);drain(g)
        a=g.submit(release.wait,2,exclusive=True)
        with pytest.raises(ComputeBusy):g.submit(lambda:None)
        release.set();a.result(2);drain(g)
        p[0]=profile(8,None)
        assert g.snapshot()['capacity']==0
        with pytest.raises(ComputeBusy):g.submit(lambda:None)
        p[0]=profile(8,8192*MIB)
        assert g.snapshot()['capacity']==1
    finally:release.set();g.close()
