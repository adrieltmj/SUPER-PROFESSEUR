import pytest
from fastapi.testclient import TestClient
from super_professeur.professor_workspace_research import review
from super_professeur.logos_omega_teaching_api import create_app

def draft():
    return {"hypothesis":"X augmente Y","prediction":"Y augmente dans les conditions C",
            "sources":[{"id":"S1","citation":"Source fictive","locator":"page 1"}],
            "evidence":[{"source_id":"S1","stance":"supports","observation":"Y augmente","limitation":"Petit échantillon"}],
            "experiments":[]}

def test_review():
    r=review(draft())
    assert r["status"]=="support_reported"
    assert r["counts"]=={"supports":1,"contradicts":0,"inconclusive":0}
    assert len(r["sha256"])==64 and review(r["draft"])==r
    assert not r["scientifically_validated"] and not r["training_authorized"]
    assert not r["source_verification_performed"] and not r["independence_verified"]

def test_conflict():
    d=draft();d["evidence"].append({"source_id":"S1","stance":"contradicts","observation":"Y diminue","limitation":"Conditions différentes"})
    r=review(d)
    assert r["status"]=="conflicting_reports"
    assert r["sha256"]!=review(draft())["sha256"]

@pytest.mark.parametrize("stance,status",[("contradicts","counterevidence_reported"),("inconclusive","insufficient_evidence"),("supports","support_reported")])
def test_stance(stance,status):
    d=draft();d["evidence"][0]["stance"]=stance
    assert review(d)["status"]==status

def test_empty_evidence():
    d=draft();d["evidence"]=[];d["sources"]=[]
    assert review(d)["status"]=="insufficient_evidence"

@pytest.mark.parametrize("key,value",[("source_id","S2"),("stance","verified"),("observation"," "),("limitation","")])
def test_invalid_evidence(key,value):
    d=draft();d["evidence"][0][key]=value
    with pytest.raises(ValueError):review(d)

def test_duplicate_observation():
    d=draft();d["evidence"].append(dict(d["evidence"][0],stance="contradicts"))
    with pytest.raises(ValueError):review(d)

def test_duplicate_source():
    d=draft();d["sources"].append(dict(d["sources"][0]))
    with pytest.raises(ValueError):review(d)

@pytest.mark.parametrize("sid",["S-1","<img>","é",""])
def test_bad_source_id(sid):
    d=draft();d["sources"][0]["id"]=sid
    with pytest.raises(ValueError):review(d)

@pytest.mark.parametrize("state,result,valid",[("planned","",True),("planned","Result",False),("reported","",False),("reported","Result",True),("independent_reported","Result",True)])
def test_experiment(state,result,valid):
    d=draft();d["experiments"]=[{"method":"Mesure","expected":"Hausse","result":result,"limitations":"Incertitude","replication":state}]
    if valid:
        r=review(d)
        assert not r["independence_verified"] and not r["scientifically_validated"]
    else:
        with pytest.raises(ValueError):review(d)

def test_api():
    c=TestClient(create_app())
    assert c.post("/workspace/research/review",json=draft()).status_code==200
    d=draft();d["training_authorized"]=True
    assert c.post("/workspace/research/review",json=d).status_code==422
