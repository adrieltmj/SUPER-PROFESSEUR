import time
from threading import Event
import pytest
from fastapi.testclient import TestClient
from super_professeur import professor_infinity_orchestrator as o
from super_professeur.logos_omega_teaching_api import create_app

def wait(getter, status):
    deadline=time.monotonic()+5
    while time.monotonic()<deadline:
        row=getter()
        if row["status"]==status:
            return row
        if row["status"] in o.TERMINAL:
            pytest.fail(str(row))
        time.sleep(.01)
    pytest.fail("Task did not reach "+status)

@pytest.mark.parametrize("kind,result",[("sum",6),("sum_squares",14)])
def test_local_tasks(kind,result):
    worker=o.Orchestrator()
    row=worker.submit(kind,values=[1,2,3])
    assert wait(lambda:worker.get(row["id"]),"completed")["result"]["result"]==result

def test_queue_limit_and_pending_cancel(monkeypatch):
    entered=Event()
    release=Event()
    def blocked():
        entered.set()
        if not release.wait(5):
            raise RuntimeError("timeout")
        return {"ok":True}
    monkeypatch.setattr(o.footprint,"report",blocked)
    worker=o.Orchestrator()
    first=worker.submit("footprint")
    assert entered.wait(3)
    try:
        queued=[worker.submit("sum",values=[i]) for i in range(3)]
        with pytest.raises(o.Busy):
            worker.submit("sum",values=[0])
        with pytest.raises(o.Busy):
            worker.cancel(first["id"])
        assert worker.cancel(queued[0]["id"])["status"]=="cancelled"
        replacement=worker.submit("sum",values=[8])
    finally:
        release.set()
    assert wait(lambda:worker.get(first["id"]),"completed")["result"]=={"ok":True}
    assert wait(lambda:worker.get(replacement["id"]),"completed")["result"]["result"]==8
    assert worker.get(queued[0]["id"])["status"]=="cancelled"

@pytest.mark.parametrize("kind,kwargs",[
    ("remote",{}),("sum",{"values":[]}),("sum",{"values":[True]}),
    ("sum",{"values":[10**10]}),("sum",{"values":[0]*257}),
    ("benchmark",{"iterations":31}),("benchmark",{"iterations":True}),
    ("footprint",{"values":[1]})])
def test_invalid(kind,kwargs):
    with pytest.raises(ValueError):
        o.Orchestrator().submit(kind,**kwargs)

def test_failure_is_reported_without_details(monkeypatch):
    def fail():
        raise RuntimeError("secret")
    monkeypatch.setattr(o.footprint,"report",fail)
    worker=o.Orchestrator()
    row=worker.submit("footprint")
    r=wait(lambda:worker.get(row["id"]),"failed")
    assert r["result"] is None and "secret" not in str(r)

def test_retention():
    worker=o.Orchestrator()
    first=None
    for i in range(o.MAX_RECORDS+1):
        row=worker.submit("sum",values=[i])
        if first is None:
            first=row["id"]
        wait(lambda:worker.get(row["id"]),"completed")
    with pytest.raises(KeyError):
        worker.get(first)

def test_api():
    c=TestClient(create_app(offline=True))
    row=c.post("/workspace/compute/tasks",json={"kind":"sum","values":[1,2,3]})
    assert row.status_code==202
    url="/workspace/compute/tasks/"+row.json()["id"]
    result=wait(lambda:c.get(url).json(),"completed")
    assert result["result"]["result"]==6
    assert c.delete(url).status_code==409
    assert c.get("/workspace/compute/tasks/unknown").status_code==404
    assert c.post("/workspace/compute/tasks",json={"kind":"remote"}).status_code==422
    assert c.post("/workspace/compute/tasks",json={"kind":"sum","values":[True]}).status_code==422
    assert 'id="compute-submit"' in c.get("/workspace").text
