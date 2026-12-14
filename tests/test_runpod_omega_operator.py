from decimal import Decimal
import pytest
from super_professeur import runpod_omega_operator as op
from super_professeur.runpod_guard import start_guarded

def replacement():
    return {"id":"replacement","name":op.REPLACEMENT_NAME,"status":"EXITED","locked":False,"cost":0.69,"gpu":{"id":op.REPLACEMENT_GPU,"count":1}}

def test_replacement_policy():
    op.check_target(replacement(),"replacement",30)
    for change in ({"id":"wrong"},{"name":"other"},{"cost":0.70},{"status":"RUNNING"},{"gpu":{"id":"NVIDIA A100-SXM4-80GB","count":1}}):
        with pytest.raises(ValueError):op.check_target({**replacement(),**change},"replacement",30)
    with pytest.raises(ValueError):op.check_target(replacement(),op.POD,30)

def test_replacement_lease_failure_stops_target():
    p=replacement();actions=[]
    def request(id,method="GET",action=None):
        assert id=="replacement"
        if action:
            actions.append(action["action"])
            p["status"]="RUNNING" if action["action"]=="start" else "EXITED"
        return p.copy()
    with pytest.raises(RuntimeError,match="lease"):
        start_guarded("replacement",30,request,policy=lambda p,m:op.check_target(p,"replacement",m))
    assert actions==["start","stop"] and p["status"]=="EXITED"

def test_failed_transfer_stops_only_selected_pod(tmp_path,monkeypatch):
    events=[]
    monkeypatch.setattr(op,"api",lambda id:replacement())
    monkeypatch.setattr(op,"start_guarded",lambda id,*a,**k:events.append(("start",id)) or {"stopAt":"test"})
    monkeypatch.setattr(op,"ready",lambda *a,**k:None)
    def fail(*a,**k):raise RuntimeError("transfer failed")
    monkeypatch.setattr(op,"send",fail)
    monkeypatch.setattr(op,"stop_with_retry",lambda id:events.append(("stop",id)))
    with pytest.raises(RuntimeError,match="transfer failed"):
        op.execute(b"bundle",tmp_path/"report.json",pod_id="replacement")
    assert events==[("start","replacement"),("stop","replacement")]
