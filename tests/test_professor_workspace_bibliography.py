import pytest
from fastapi.testclient import TestClient
from super_professeur import professor_workspace_bibliography as b
from super_professeur.science import Publication,digest
from super_professeur.logos_omega_teaching_api import create_app

def test_disabled(monkeypatch):
    monkeypatch.delenv("SP_WORKSPACE_RESEARCH_NETWORK",raising=False)
    monkeypatch.setattr(b.crossref,"acquire",lambda *a:pytest.fail("Unexpected network"))
    c=TestClient(create_app())
    assert c.get("/workspace/research/bibliography/status").json()["enabled"] is False
    assert c.post("/workspace/research/bibliography",json={"query":"physics","rows":5,"consent":True}).status_code==403

def test_consent(monkeypatch):
    monkeypatch.setenv("SP_WORKSPACE_RESEARCH_NETWORK","1")
    monkeypatch.setattr(b.crossref,"acquire",lambda *a:pytest.fail("Unexpected network"))
    with pytest.raises(b.NetworkDisabled):b.Bibliography().search("physics",5,False)

def test_metadata_and_cooldown(monkeypatch):
    monkeypatch.setenv("SP_WORKSPACE_RESEARCH_NETWORK","1")
    p=Publication("10.1234/test","Test article",2020,"journal-article")
    calls=[]
    def fake(q,n):
        calls.append((q,n));return [p,p]
    monkeypatch.setattr(b.crossref,"acquire",fake)
    c=TestClient(create_app())
    payload={"query":"physics","rows":5,"consent":True}
    r=c.post("/workspace/research/bibliography",json=payload)
    assert r.status_code==200
    data=r.json()
    assert data["count"]==1 and data["metadata_only"]
    assert data["records"][0]["sha256"]==digest(p.record())
    assert not data["scientific_claim_verified"] and not data["training_authorized"] and not data["stored"]
    assert not data["retraction_checked"] and not data["full_text_retrieved"]
    assert c.post("/workspace/research/bibliography",json=payload).status_code==429
    assert calls==[("physics",5)]

@pytest.mark.parametrize("query,rows",[("",5),(" ",5),("a\nb",5),("a"*301,5),("physics",21),("physics",True)])
def test_invalid(monkeypatch,query,rows):
    monkeypatch.setenv("SP_WORKSPACE_RESEARCH_NETWORK","1")
    monkeypatch.setattr(b.crossref,"acquire",lambda *a:pytest.fail("Unexpected network"))
    with pytest.raises(ValueError):b.Bibliography().search(query,rows,True)

def test_provider_failure(monkeypatch):
    monkeypatch.setenv("SP_WORKSPACE_RESEARCH_NETWORK","1")
    def fail(*a):raise b.crossref.AcquisitionError("external detail")
    monkeypatch.setattr(b.crossref,"acquire",fail)
    r=TestClient(create_app()).post("/workspace/research/bibliography",json={"query":"physics","rows":1,"consent":True})
    assert r.status_code==502 and "external detail" not in r.text

def test_invalid_metadata(monkeypatch):
    monkeypatch.setenv("SP_WORKSPACE_RESEARCH_NETWORK","1")
    p=Publication("10.1234/test","a\x00b",2020,"journal-article")
    monkeypatch.setattr(b.crossref,"acquire",lambda *a:[p])
    assert b.Bibliography().search("physics",1,True)["records"]==[]

def test_concurrent(monkeypatch):
    monkeypatch.setenv("SP_WORKSPACE_RESEARCH_NETWORK","1")
    monkeypatch.setattr(b.crossref,"acquire",lambda *a:pytest.fail("Unexpected network"))
    service=b.Bibliography()
    with service._lock:
        with pytest.raises(b.SearchBusy):service.search("physics",1,True)
