from dataclasses import replace
import pytest
from super_professeur import professor_infinity_distributed as d

def transport(request, remaining):
    assert remaining > 0
    return d.compute_shard(request)

def controller(fn=transport, budget=1000):
    return d.Controller(remote_allowed=True, budget_microusd=budget,
                        transport=fn, destination="operator-test-worker")

def approve(c, j):
    c.approve(j, confirmed_fingerprint=j.fingerprint,
              confirmed_destination="operator-test-worker", consent=True)

@pytest.mark.parametrize("op,expected",[("sum",2),("sum_squares",54)])
@pytest.mark.parametrize("shards",[1,2,3])
def test_local_remote_equivalence(op,expected,shards):
    j=d.prepare([-5,2,5],operation=op,shards=shards,estimated_microusd=200)
    c=controller()
    assert c.execute(j)["result"]==expected
    assert c.remaining_microusd==1000
    approve(c,j)
    assert c.execute(j,remote=True)["result"]==expected
    assert c.remaining_microusd==800
    with pytest.raises(PermissionError):
        c.execute(j,remote=True)
    with pytest.raises(PermissionError):
        approve(c,j)

def test_remote_disabled_default():
    j=d.prepare([1,2])
    with pytest.raises(PermissionError):
        d.Controller().execute(j,remote=True)
    with pytest.raises(ValueError):
        d.Controller(remote_allowed=True)

@pytest.mark.parametrize("consent,destination,fingerprint",[
    (False,"operator-test-worker","correct"),
    (True,"unexpected-worker","correct"),
    (True,"operator-test-worker","wrong")])
def test_approval_requires_all_fields(consent,destination,fingerprint):
    j=d.prepare([1,2])
    c=controller()
    with pytest.raises(PermissionError):
        c.approve(j,consent=consent,confirmed_destination=destination,
                  confirmed_fingerprint=j.fingerprint if fingerprint=="correct" else "wrong")

def test_modified_job_cannot_reuse_approval():
    j=d.prepare([1,2])
    c=controller()
    approve(c,j)
    with pytest.raises(PermissionError):
        c.execute(replace(j,values=(9,2)),remote=True)
    assert c.execute(j,remote=True)["result"]==3

def test_budget_checked_at_dispatch():
    a=d.prepare([1,2],estimated_microusd=600)
    b=d.prepare([3,4],estimated_microusd=600)
    c=controller()
    approve(c,a)
    approve(c,b)
    c.execute(a,remote=True)
    with pytest.raises(PermissionError):
        c.execute(b,remote=True)
    assert c.remaining_microusd==400

def test_budget_checked_at_approval():
    c=controller(budget=100)
    with pytest.raises(PermissionError):
        approve(c,d.prepare([1,2],estimated_microusd=101))

@pytest.mark.parametrize("field,value",[("result",999),("result",True),("shard",False),("digest","bad"),("job_id","bad")])
def test_invalid_worker_response_is_not_retried(field,value):
    calls=[]
    def bad(request,remaining):
        calls.append(request)
        return {**d.compute_shard(request),field:value}
    c=controller(bad)
    j=d.prepare([1,2],estimated_microusd=10)
    approve(c,j)
    with pytest.raises(ValueError):
        c.execute(j,remote=True)
    assert len(calls)==1 and c.remaining_microusd==990
    with pytest.raises(PermissionError):
        c.execute(j,remote=True)

def test_transport_failure_no_fallback():
    def fail(*args):
        raise OSError("unavailable")
    c=controller(fail)
    j=d.prepare([1,2])
    approve(c,j)
    with pytest.raises(OSError):
        c.execute(j,remote=True)

def test_deadline_checked_after_transport(monkeypatch):
    times=iter([0,0,31])
    monkeypatch.setattr(d,"monotonic",lambda:next(times))
    j=d.prepare([1,2],timeout_seconds=30)
    c=controller()
    approve(c,j)
    with pytest.raises(TimeoutError):
        c.execute(j,remote=True)

@pytest.mark.parametrize("values,kwargs",[
    ([],{}),([True,2],{}),([1,10**10],{}),([1,2],{"shards":3}),
    ([1,2],{"operation":"eval"}),([1,2],{"timeout_seconds":121}),
    ([1,2],{"estimated_microusd":-1}),([0]*4097,{})])
def test_invalid_inputs(values,kwargs):
    with pytest.raises(ValueError):
        d.prepare(values,**kwargs)

def test_worker_integrity():
    j=d.prepare([1,2])
    request=next(d.split(j))
    request["values"]=[3]
    with pytest.raises(ValueError):
        d.compute_shard(request)
