import sqlite3
import pytest
from fastapi.testclient import TestClient
from super_professeur.config import Settings
from super_professeur.main import create_app
from super_professeur.contracts import Evidence, EvidenceState, ReleaseGate, Engine, ModelRequest, validate_registry
from super_professeur.auth import Auth, AuthError, RateLimited, token_hash
from super_professeur.storage import Store

@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"db.sqlite3")))) as c:
        yield c

def account(c, username="student", password="correct-long-password"):
    payload={"username":username,"password":password}
    assert c.post("/auth/register",json=payload).status_code==201
    response=c.post("/auth/login",json=payload)
    assert response.status_code==200
    return {"Authorization":"Bearer "+response.json()["access_token"]}

def test_health_and_ready(client):
    assert client.get("/health").json()["version"]=="0.19.0"
    assert client.get("/ready").status_code==200
    assert len(client.get("/engines").json())==15

def test_auth_lifecycle(client):
    headers=account(client)
    assert client.get("/me",headers=headers).json()=={"username":"student"}
    assert client.post("/auth/logout",headers=headers,content=b"").status_code==200
    assert client.get("/me",headers=headers).status_code==401

def test_isolation(client):
    a=account(client,"student1")
    b=account(client,"student2")
    assert client.post("/me/lessons/python-variables/attempts",headers=a,json={"response":"5"}).json()["correct"]
    assert client.post("/me/lessons/python-variables/attempts",headers=a,json={"response":"9"}).json()["correct"] is False
    assert client.get("/me/progress",headers=a).json()["lessons"]==[{"lesson_id":"python-variables","attempts":2,"correct":1}]
    assert client.get("/me/progress",headers=b).json()["lessons"]==[]
    assert client.get("/me/progress").status_code==401

def test_persistence(tmp_path):
    settings=Settings(database=str(tmp_path/"db.sqlite3"))
    with TestClient(create_app(settings)) as c:
        h=account(c)
        c.post("/me/lessons/math-equations/attempts",headers=h,json={"response":"4"})
    with TestClient(create_app(settings)) as c:
        assert c.get("/me/progress",headers=h).json()["lessons"][0]["correct"]==1

def test_duplicate_and_wrong_password(client):
    account(client)
    assert client.post("/auth/register",json={"username":"student","password":"another-long-password"}).status_code==409
    assert client.post("/auth/login",json={"username":"student","password":"another-long-password"}).status_code==401

@pytest.mark.parametrize("username,password",[("UPPER","long-password-123"),("ab","long-password-123"),("normal","short"),("normal","x"*129)])
def test_invalid_credentials(client,username,password):
    assert client.post("/auth/register",json={"username":username,"password":password}).status_code==422

def test_request_limit(client):
    assert client.post("/auth/register",content=b"x"*17000).status_code==413

def test_headers(client):
    r=client.get("/health")
    assert r.headers["cache-control"]=="no-store"
    assert r.headers["x-content-type-options"]=="nosniff"

def test_rate_limit(client):
    for _ in range(8):
        assert client.post("/auth/login",json={"username":"missing","password":"wrong-password-123"}).status_code==401
    assert client.post("/auth/login",json={"username":"missing","password":"wrong-password-123"}).status_code==429

def test_stored_credentials_and_expiry(tmp_path):
    store=Store(str(tmp_path/"db.sqlite3"))
    store.initialize()
    now=[100]
    auth=Auth(store,60,clock=lambda:now[0])
    auth.register("student","correct-long-password")
    token=auth.login("student","correct-long-password")
    with store.connect() as db:
        assert db.execute("SELECT password_hash FROM users").fetchone()[0]!="correct-long-password"
        assert db.execute("SELECT token_hash FROM sessions").fetchone()[0]==token_hash(token)
    assert auth.resolve(token)["username"]=="student"
    now[0]=160
    with pytest.raises(AuthError):
        auth.resolve(token)

def test_rate_window(tmp_path):
    store=Store(str(tmp_path/"db.sqlite3"))
    store.initialize()
    now=[100]
    auth=Auth(store,60,clock=lambda:now[0])
    auth.limit("bucket",maximum=1,window=10)
    with pytest.raises(RateLimited):
        auth.limit("bucket",maximum=1,window=10)
    now[0]=110
    auth.limit("bucket",maximum=1,window=10)

def test_future_schema_rejected(tmp_path):
    store=Store(str(tmp_path/"db.sqlite3"))
    store.initialize()
    with sqlite3.connect(store.path) as db:
        db.execute("PRAGMA user_version=2")
    with pytest.raises(RuntimeError):
        store.initialize()

@pytest.mark.parametrize("state",[EvidenceState.HYPOTHESIS,EvidenceState.SUPPORTED,EvidenceState.REJECTED])
def test_evidence_not_fact(state):
    assert not Evidence("source","method",state,"reviewer").eligible_for_teaching_as_fact()

def test_review_required():
    assert not Evidence("source","method",EvidenceState.INDEPENDENTLY_REPRODUCED).eligible_for_teaching_as_fact()
    assert Evidence("source","method",EvidenceState.INDEPENDENTLY_REPRODUCED,"reviewer").eligible_for_teaching_as_fact()

@pytest.mark.parametrize("gate",[ReleaseGate(.8,.7,0,True,True),ReleaseGate(.8,.9,1,True,True),ReleaseGate(.8,.9,0,False,True),ReleaseGate(.8,.9,0,True,False)])
def test_release_blocked(gate):
    assert not gate.permits_release()

def test_release_allowed():
    assert ReleaseGate(.8,.9,0,True,True).permits_release()

def test_registry():
    validate_registry()
    with pytest.raises(ValueError):
        validate_registry((Engine("A","a","planned",("B",)),Engine("B","b","planned",("A",))))
    with pytest.raises(ValueError):
        validate_registry((Engine("A","a","planned",("B",)),))

def test_model_limits():
    with pytest.raises(ValueError):
        ModelRequest("test",5000)
