import hashlib
import json
import pytest
from fastapi.testclient import TestClient
from super_professeur import professor_infinity_offline as o
from super_professeur.logos_omega_teaching_api import create_app
from super_professeur.professor_workspace_documents import SECTIONS

def draft():
    return {"document":{"title":"Science locale","author":"Élève",
        "sections":{k:"" for k in SECTIONS},"equations":["x=2"],"references":[]},
        "research":{"hypothesis":"H","prediction":"P","sources":[],"evidence":[],"experiments":[]}}

def test_roundtrip():
    data=draft()
    text=o.export_snapshot(data)
    assert text==o.export_snapshot(data)
    result=o.restore_snapshot(text)
    assert result["data"]==data
    assert not result["authenticated"] and not result["stored"] and not result["training_authorized"]

def test_tamper():
    envelope=json.loads(o.export_snapshot(draft()))
    envelope["data"]["document"]["title"]="Modified"
    with pytest.raises(ValueError):
        o.restore_snapshot(json.dumps(envelope))

@pytest.mark.parametrize("key,value",[("version",2),("version",True),("format","other"),("sha256","bad")])
def test_invalid_envelope(key,value):
    envelope=json.loads(o.export_snapshot(draft()))
    envelope[key]=value
    with pytest.raises(ValueError):
        o.restore_snapshot(json.dumps(envelope))

@pytest.mark.parametrize("text",['{"version":1,"version":1}',"[]","null","x"," "*600001])
def test_invalid_encoding(text):
    with pytest.raises(ValueError):
        o.restore_snapshot(text)

def test_valid_checksum_invalid_payload():
    payload={"version":1,"format":"sp-workspace","data":{"document":{"title":"invalid"}}}
    envelope={**payload,"sha256":hashlib.sha256(o.canonical(payload)).hexdigest()}
    with pytest.raises(ValueError):
        o.restore_snapshot(o.canonical(envelope).decode())

@pytest.mark.parametrize("data",[{},{"weights":"secret"},{"research":{}},{"document":{}},[]])
def test_invalid_sections(data):
    with pytest.raises(ValueError):
        o.export_snapshot(data)

def test_offline_api(monkeypatch):
    monkeypatch.setenv("SP_WORKSPACE_RESEARCH_NETWORK","1")
    monkeypatch.setenv("SP_OFFLINE","1")
    c=TestClient(create_app(experimental_provider=object()))
    assert c.get("/workspace/offline/status").json()["offline_mode"]
    assert not c.get("/workspace/research/bibliography/status").json()["enabled"]
    assert not c.get("/health").json()["neural_available"]
    assert c.post("/workspace/research/bibliography",json={"query":"physics","rows":1,"consent":True}).status_code==403
    assert c.post("/experimental/draft",json={"question":"Explain gravity","language":"en"}).status_code==503
    assert c.post("/workspace/calculate",json={"left":"2","operation":"add","right":"3"}).json()["value"]=="5"
    assert c.get("/workspace").status_code==200

def test_backup_api():
    c=TestClient(create_app(offline=True))
    result=c.post("/workspace/offline/export",json={"data":draft()})
    assert result.status_code==200
    assert result.headers["cache-control"]=="no-store"
    restored=c.post("/workspace/offline/restore",json={"snapshot":result.text})
    assert restored.status_code==200
    assert restored.json()["data"]==draft()
    assert c.post("/workspace/offline/restore",json={"snapshot":"bad"}).status_code==422
    assert c.post("/workspace/offline/export",json={"data":{"credentials":"no"}}).status_code==422

def test_online_compatibility(monkeypatch):
    monkeypatch.setenv("SP_WORKSPACE_RESEARCH_NETWORK","1")
    c=TestClient(create_app(offline=False))
    assert c.get("/workspace/research/bibliography/status").json()["enabled"]
    assert not c.get("/workspace/offline/status").json()["offline_mode"]
