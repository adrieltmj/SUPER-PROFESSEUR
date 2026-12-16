import asyncio
import threading
import time
import pytest
from super_professeur.sapiens_v7_compute_gate import ComputeGate, ComputeBusy
from super_professeur.sapiens_v7_titan_host import profile, MIB


def gate(ram=2048*MIB):
    return ComputeGate(lambda:profile(4,ram))


def drained(g):
    end=time.monotonic()+3
    while g.metrics()['active'] and time.monotonic()<end:
        time.sleep(.005)
    assert g.metrics()['active']==0


def test_success_and_privacy():
    g=gate()
    try:
        assert asyncio.run(g.run(lambda:'private-fixture'))=='private-fixture'
        m=g.metrics()
        assert m['accepted']==m['completed']==m['peak_active']==1
        assert m['reservation_wall_ns']>0 and m['worker_thread_cpu_ns']>0
        assert 'private-fixture' not in repr(m)
        assert not m['energy_measured'] and not m['child_cpu_measured'] and not m['gpu_time_measured']
        m['accepted']=1000
        assert g.metrics()['accepted']==1
    finally:g.close()


def test_deadline_does_not_release_capacity():
    g=gate();release=threading.Event();entered=threading.Event()
    def work():entered.set();release.wait(3);return 'done'
    try:
        with pytest.raises(TimeoutError):asyncio.run(g.run(work,timeout=.05))
        assert entered.is_set()
        m=g.metrics();assert m['await_deadline']==1 and m['active']==1 and m['completed']==0
        with pytest.raises(ComputeBusy):g.submit(lambda:None)
        release.set();drained(g)
        m=g.metrics();assert m['refused']==1 and m['completed']==1 and m['reservation_wall_ns']>=50_000_000
    finally:release.set();g.close()


def test_worker_timeout_is_not_await_deadline():
    g=gate()
    def fail():raise TimeoutError('fixture')
    try:
        with pytest.raises(TimeoutError,match='fixture'):asyncio.run(g.run(fail))
        m=g.metrics();assert m['failed']==1 and m['await_deadline']==0
    finally:g.close()


def test_cancellation_during_work():
    g=gate();entered=threading.Event();release=threading.Event()
    def work():entered.set();release.wait(3)
    async def scenario():
        task=asyncio.create_task(g.run(work))
        for _ in range(200):
            if entered.is_set():break
            await asyncio.sleep(.005)
        assert entered.is_set();task.cancel()
        with pytest.raises(asyncio.CancelledError):await task
        assert g.metrics()['await_cancelled']==1 and g.metrics()['active']==1
    try:
        asyncio.run(scenario());release.set();drained(g)
        assert g.metrics()['completed']==1
    finally:release.set();g.close()


def test_concurrency_and_accounting():
    g=gate(8192*MIB);release=threading.Event()
    try:
        a=g.submit(release.wait,3);b=g.submit(release.wait,3)
        with pytest.raises(ComputeBusy):g.submit(lambda:None)
        assert g.metrics()['peak_active']==2
        release.set();a.result(3);b.result(3);drained(g)
        m=g.metrics();assert m['accepted']==m['completed']+m['failed']+m['cancelled_before_start']+m['active']==2
    finally:release.set();g.close()


def test_refusal_and_submit_failure(monkeypatch):
    g=gate(0)
    try:
        with pytest.raises(ComputeBusy):g.submit(lambda:None)
        assert g.metrics()['accepted']==0 and g.metrics()['refused']==1
    finally:g.close()
    g=gate()
    def fail(*args):raise RuntimeError('fixture')
    monkeypatch.setattr(g._pool,'submit',fail)
    try:
        with pytest.raises(RuntimeError):g.submit(lambda:None,exclusive=True)
        assert not g.snapshot()['exclusive']
        assert g.metrics()['submit_failed']==1 and g.metrics()['active']==0
    finally:g.close()
