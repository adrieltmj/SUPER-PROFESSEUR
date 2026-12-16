import asyncio
import threading
import pytest
from super_professeur.sapiens_v7_scheduler import LocalScheduler, ScheduleRefused
from super_professeur.sapiens_v7_compute_gate import ComputeGate
from super_professeur.sapiens_v7_titan_host import profile, MIB


def make_gate():
    return ComputeGate(lambda:profile(4,4096*MIB))


def test_priority_fairness_and_fifo():
    async def scenario():
        g=make_gate();s=LocalScheduler(g);order=[]
        def work(x):order.append(x);return x
        try:
            fs=[s.submit(work,'n1'),s.submit(work,'n2'),s.submit(work,'h1',priority='high'),s.submit(work,'h2',priority='high'),s.submit(work,'h3',priority='high')]
            assert await asyncio.gather(*fs)==['n1','n2','h1','h2','h3']
            assert order==['h1','h2','n1','h3','n2']
        finally:await s.close();g.close()
    asyncio.run(scenario())


def test_queue_bounds_and_cancelled_pending():
    async def scenario():
        g=make_gate();s=LocalScheduler(g,max_pending=2);calls=[]
        try:
            a=s.submit(lambda:calls.append('a'));b=s.submit(lambda:calls.append('b'))
            with pytest.raises(ScheduleRefused):s.submit(lambda:None)
            a.cancel();c=s.submit(lambda:calls.append('c'))
            await asyncio.gather(b,c)
            assert calls==['b','c']
        finally:await s.close();g.close()
    asyncio.run(scenario())


def test_expired_pending_never_starts():
    async def scenario():
        g=make_gate();s=LocalScheduler(g);release=threading.Event();calls=[]
        try:
            a=s.submit(release.wait,2);b=s.submit(lambda:calls.append('expired'),timeout=.02)
            await asyncio.sleep(.06);release.set();await a
            with pytest.raises(TimeoutError):await b
            assert not calls
        finally:release.set();await s.close();g.close()
    asyncio.run(scenario())


def test_failure_no_retry_and_next_job():
    async def scenario():
        g=make_gate();s=LocalScheduler(g);calls=[]
        def fail():calls.append(1);raise ValueError('fixture')
        try:
            a=s.submit(fail);b=s.submit(lambda:'ok')
            with pytest.raises(ValueError):await a
            assert await b=='ok' and calls==[1]
        finally:await s.close();g.close()
    asyncio.run(scenario())


def test_close_keeps_actual_reservation_until_completion():
    async def scenario():
        g=make_gate();s=LocalScheduler(g);entered=threading.Event();release=threading.Event()
        def work():entered.set();release.wait(2)
        try:
            a=s.submit(work);b=s.submit(lambda:None)
            for _ in range(200):
                if entered.is_set():break
                await asyncio.sleep(.005)
            assert entered.is_set()
            await s.close()
            assert a.cancelled() and b.cancelled() and g.metrics()['active']==1
            with pytest.raises(ScheduleRefused):s.submit(lambda:None)
        finally:release.set();await s.close();g.close()
    asyncio.run(scenario())


def test_invalid_parameters_and_deadline():
    async def scenario():
        g=make_gate();s=LocalScheduler(g)
        try:
            for kw in ({'priority':'urgent'},{'timeout':float('nan')},{'timeout':True},{'timeout':121},{'exclusive':1}):
                with pytest.raises(ValueError):s.submit(lambda:None,**kw)
        finally:await s.close();g.close()
    asyncio.run(scenario())
