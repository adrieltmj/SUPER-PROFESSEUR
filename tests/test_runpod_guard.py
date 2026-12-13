from datetime import datetime, timezone
import pytest
from super_professeur.runpod_guard import check_pod, deadline, start_guarded, stop_verified

def pod():
    return {"name":"SUPER-PROFESSEUR-TRAINING-01","status":"EXITED",
            "locked":False,"cost":0.59,"gpu":{"id":"NVIDIA A40","count":1}}

def test_deadline():
    assert deadline(15,datetime(2026,1,1,tzinfo=timezone.utc))=="2026-01-01T00:15:00Z"
    for invalid in (0,31,True,1.5):
        with pytest.raises(ValueError):
            deadline(invalid)

def test_policy():
    check_pod(pod(),30)
    for field,value in (("cost",0.60),("locked",True),("status","RUNNING"),("name","other"),("cost","NaN")):
        p=pod()
        p[field]=value
        with pytest.raises(ValueError):
            check_pod(p,15)

class Fake:
    def __init__(self, lose_lease=False):
        self.p=pod()
        self.lose_lease=lose_lease
        self.actions=[]
    def __call__(self,id,method="GET",action=None):
        if action:
            self.actions.append(action)
            if action["action"]=="start":
                self.p.update(status="RUNNING",stopAt=None if self.lose_lease else action["stopAt"])
            else:
                self.p.update(status="EXITED",stopAt=None)
        return dict(self.p)

def test_guard():
    fake=Fake()
    result=start_guarded("test",15,fake)
    assert result["stopAt"]
    assert fake.actions[0]["action"]=="start"
    assert stop_verified("test",fake)["status"]=="EXITED"

def test_missing_lease_forces_stop():
    fake=Fake(True)
    with pytest.raises(RuntimeError,match="lease"):
        start_guarded("test",15,fake)
    assert fake.p["status"]=="EXITED"
    assert fake.actions[-1]["action"]=="stop"
