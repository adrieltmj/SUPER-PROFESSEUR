import asyncio
import threading
import pytest
from super_professeur.sapiens_v7_compute_gate import ComputeGate, ComputeBusy, compute_capacity
from super_professeur.sapiens_v7_titan_host import profile, MIB
from super_professeur.providers import LocalModel, ProviderError
from super_professeur.contracts import ModelRequest


def test_capacity():
    assert compute_capacity(profile(16,None)) == 0
    assert compute_capacity(profile(16,511*MIB)) == 0
    assert compute_capacity(profile(2,8192*MIB)) == 1
    assert compute_capacity(profile(4,4096*MIB)) == 2


def test_timeout_retains_reservation_until_worker_finishes():
    async def scenario():
        gate=ComputeGate(lambda:profile(2,2048*MIB)); entered=threading.Event(); release=threading.Event()
        def blocking():
            entered.set(); release.wait(2); return 'ok'
        try:
            with pytest.raises(TimeoutError): await gate.run(blocking,timeout=.03)
            assert entered.is_set() and gate.snapshot()['active']==1
            with pytest.raises(ComputeBusy): await gate.run(lambda:'unexpected')
            release.set()
            for _ in range(200):
                if not gate.snapshot()['active']:break
                await asyncio.sleep(.005)
            assert await gate.run(lambda:'ok')=='ok'
        finally: release.set();gate.close()
    asyncio.run(scenario())


def test_cancel_and_exclusive_and_shrinking_budget():
    async def scenario():
        current=[profile(8,8192*MIB)];gate=ComputeGate(lambda:current[0]);release=threading.Event();entered=threading.Event()
        def blocking():entered.set();release.wait(2)
        try:
            task=asyncio.create_task(gate.run(blocking,exclusive=True))
            for _ in range(200):
                if entered.is_set():break
                await asyncio.sleep(.005)
            assert entered.is_set()
            task.cancel()
            with pytest.raises(asyncio.CancelledError):await task
            assert gate.snapshot()['exclusive']
            with pytest.raises(ComputeBusy):gate.submit(lambda:None)
            current[0]=profile(1,None);release.set()
            for _ in range(200):
                if not gate.snapshot()['active']:break
                await asyncio.sleep(.005)
            assert not gate.snapshot()['exclusive']
            with pytest.raises(ComputeBusy):gate.submit(lambda:None)
        finally:release.set();gate.close()
    asyncio.run(scenario())


def test_two_slots_and_exception_release():
    gate=ComputeGate(lambda:profile(8,8192*MIB));release=threading.Event()
    try:
        a=gate.submit(release.wait,2);b=gate.submit(release.wait,2)
        with pytest.raises(ComputeBusy):gate.submit(lambda:None)
        release.set();a.result(2);b.result(2)
        import time
        for _ in range(200):
            if not gate.snapshot()['active']:break
            time.sleep(.005)
        def fail():raise ValueError('fixture')
        with pytest.raises(ValueError):gate.submit(fail).result(2)
        for _ in range(200):
            if not gate.snapshot()['active']:break
            time.sleep(.005)
        assert gate.snapshot()['active']==0
    finally:release.set();gate.close()
    with pytest.raises(ComputeBusy):gate.submit(lambda:None)


def test_local_model_shared_gate_without_inference():
    async def scenario():
        gate=ComputeGate(lambda:profile(2,2048*MIB));release=threading.Event()
        def send(payload):release.wait(2);return {'response':'fixture','done':True}
        a=LocalModel('one',send,gate=gate,timeout=.03);b=LocalModel('two',send,gate=gate)
        try:
            with pytest.raises(ProviderError,match='timed out'):await a.generate(ModelRequest('fixture'))
            with pytest.raises(ProviderError,match='capacity unavailable'):await b.generate(ModelRequest('fixture'))
            release.set()
            for _ in range(200):
                if not gate.snapshot()['active']:break
                await asyncio.sleep(.005)
            assert (await b.generate(ModelRequest('fixture'))).text=='fixture'
        finally:release.set();gate.close()
    asyncio.run(scenario())


def test_cpu_adapter_exclusive_without_loading_model(monkeypatch):
    from super_professeur import sapiens_cpu
    from super_professeur.contracts import ModelResponse
    async def scenario():
        gate=ComputeGate(lambda:profile(8,8192*MIB));release=threading.Event();entered=threading.Event()
        monkeypatch.setattr(sapiens_cpu,'LOCAL_COMPUTE',gate)
        cpu=sapiens_cpu.CPUModel.__new__(sapiens_cpu.CPUModel)
        def generate(request):entered.set();release.wait(2);return ModelResponse('fixture','cpu')
        cpu._generate=generate
        try:
            task=asyncio.create_task(cpu.generate(ModelRequest('fixture')))
            for _ in range(200):
                if entered.is_set():break
                await asyncio.sleep(.005)
            assert entered.is_set() and gate.snapshot()['exclusive']
            with pytest.raises(ProviderError,match='capacity unavailable'):await cpu.generate(ModelRequest('fixture'))
            release.set();assert (await task).text=='fixture'
        finally:release.set();gate.close()
    asyncio.run(scenario())
