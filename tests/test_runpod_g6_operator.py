import pytest
from super_professeur import runpod_g6_operator as op

def target():
    return {"id":op.POD,"name":op.NAME,"status":"EXITED","locked":False,"cost":0.59,
            "gpu":{"id":"NVIDIA A40","count":1},"mounts":{"persistent":{"path":"/workspace","size":100}}}

def test_exact_retained_pod_policy():
    op.policy(target(),30)
    for change in ({"id":"other"},{"name":"other"},{"status":"RUNNING"},{"cost":0.60},
                   {"mounts":{"persistent":{"path":"/workspace","size":99}}}):
        with pytest.raises(ValueError):
            op.policy({**target(),**change},30)

def test_g6_transfer_failure_stops_retained_pod(monkeypatch,tmp_path):
    events=[]
    monkeypatch.setattr(op,"api",lambda id:target())
    monkeypatch.setattr(op,"start_guarded",lambda id,*a,**k:events.append(("start",id)) or {"stopAt":"verified"})
    monkeypatch.setattr(op,"ready",lambda *a,**k:None)
    def fail(*a,**k):raise RuntimeError("transfer failure")
    monkeypatch.setattr(op,"send",fail)
    monkeypatch.setattr(op,"stop_with_retry",lambda id:events.append(("stop",id)))
    with pytest.raises(RuntimeError,match="transfer failure"):
        op.execute(b"bundle",tmp_path/"report.xml")
    assert events==[("start",op.POD),("stop",op.POD)]
