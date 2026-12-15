import pytest
from super_professeur.athena_inquiry import Inquiry,challenge,grade,experiment_plan,experiment_review,KINDS
from super_professeur.storage import Store
from super_professeur.auth import Auth
from super_professeur.main import create_app
from super_professeur.config import Settings
from fastapi.testclient import TestClient

def solution(kind,k):
    if kind!="design":return challenge(kind,k)["expected"]
    return {"l1":str(3*k),"w1":str(4*k),"l2":str(2*k),"w2":str(6*k)}

def test_experiment():
    p=experiment_plan("10","10","1/2")
    r=experiment_review(p,["9","10","11"])
    assert r["mean_cm"]=="10" and r["range_cm"]=="2" and r["prediction_within_tolerance"]
    assert not r["measurement_provenance_verified"]
    with pytest.raises(ValueError):experiment_review(p|{"tolerance_cm":"10"},["9","10","11"])

def test_design():
    t=challenge("design",2)
    assert grade(t,solution("design",2))["correct"]
    assert not grade(t,{"l1":"6","w1":"8","l2":"8","w2":"6"})["correct"]

def test_delayed_transfer(tmp_path):
    s=Store(str(tmp_path/"db.sqlite"));s.initialize();auth=Auth(s,3600)
    for name in ("student","other"):auth.register(name,"long-test-password")
    owner=auth.resolve(auth.login("student","long-test-password"))["id"]
    other=auth.resolve(auth.login("other","long-test-password"))["id"]
    now=[1000];m=Inquiry(s,clock=lambda:now[0],draw=lambda n:0);m.initialize()
    for kind in KINDS:
        for _ in range(2):
            r=m.start(owner,kind);ident=r["id"]
            assert "expected" not in r
            with pytest.raises(LookupError):m.get(other,ident)
            r=m.submit(owner,ident,solution(kind,2))
            assert r["correct"] and r["next"]["phase"]=="review_wait" and r["next"]["question"] is None
            with pytest.raises(ValueError):m.submit(owner,ident,solution(kind,3))
            with pytest.raises(ValueError):m.hint(owner,ident)
            now[0]+=86400
            assert m.get(owner,ident)["phase"]=="transfer"
            assert m.submit(owner,ident,solution(kind,3))["correct"]
    assert m.assessment(owner)["signal"]=="bounded_delayed_transfer_evidence"
    r=m.start(owner,"critical")
    assert m.assessment(owner)["signal"]=="more_evidence_needed"
    m.hint(owner,r["id"])
    assert m.submit(owner,r["id"],solution("critical",2))["next"]["initial_assisted"]
    assert m.clear(other)==0

def test_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"db.sqlite")))) as c:
        path="/v3/athena/inquiry"
        assert c.get(path+"/assessment").status_code==401
        u={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=u).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        r=c.post(path+"/challenges",json={"kind":"critical"},headers=h)
        assert r.status_code==201 and r.json()["phase"]=="initial"
        assert c.post(path+"/challenges/"+r.json()["id"]+"/hint",headers=h).json()["assisted"]
        assert c.delete(path+"/history",headers=h).json()["deleted"]==1
