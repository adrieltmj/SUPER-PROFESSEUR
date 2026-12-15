import pytest
from super_professeur.athena_adaptive import Athena,evidence,exercise,DAY
from super_professeur.storage import Store

@pytest.fixture
def setup(tmp_path):
    store=Store(str(tmp_path/"athena.db"));store.initialize()
    with store.connect() as db:
        db.executemany("INSERT INTO users(id,username,password_hash,created_at) VALUES(?,?,?,0)",[(1,"one","x"),(2,"two","x")])
    now=[100000]
    values=iter(range(40))
    a=Athena(store,clock=lambda:now[0],draw=lambda n:next(values));a.initialize()
    return a,now

def test_private_and_assisted(setup):
    a,now=setup
    x=a.issue(1,"arithmetic",1)
    assert "answer" not in x
    with pytest.raises(LookupError):a.hint(2,x["id"])
    assert a.hint(1,x["id"])["assisted"]
    assert a.submit(1,x["id"],"5")["correct"]
    with pytest.raises(LookupError):a.submit(1,x["id"],"5")
    p=a.profile(1)["skills"][0]
    assert p["attempts_recent"]==1 and p["unassisted_attempts"]==0
    assert a.profile(2)["skills"][0]["attempts_recent"]==0
    assert a.clear(2)==0 and a.clear(1)==1

def test_retention(setup):
    a,now=setup
    for i,level in enumerate([1,1,2,2]):
        if i==3:now[0]+=DAY
        x=a.issue(1,"arithmetic",level)
        _,answer,_=exercise("arithmetic",level,2+2*i,3+2*i)
        assert a.submit(1,x["id"],answer)["correct"]
    p=a.profile(1)
    assert p["skills"][0]["signal"]=="retention_evidence"
    assert p["skills"][1]["prerequisites_ready"]
    now[0]+=3*DAY
    assert not a.profile(1)["skills"][1]["prerequisites_ready"]

def test_expiry_and_duplicate(setup):
    a,now=setup
    x=a.issue(1,"equations",1)
    now[0]+=900
    with pytest.raises(LookupError):a.submit(1,x["id"],"3")
    rows=[{"hint_used":0,"correct":1,"question_hash":"same","level":2,"answered":i*DAY} for i in range(5)]
    assert evidence(rows,now[0])["signal"]=="practice_needed"

def test_api(tmp_path):
    from fastapi.testclient import TestClient
    from super_professeur.main import create_app
    from super_professeur.config import Settings
    with TestClient(create_app(Settings(database=str(tmp_path/"api.db")))) as c:
        path="/v3/athena"
        assert c.get(path+"/profile").status_code==401
        u={"username":"student","password":"long-test-password"}
        c.post("/auth/register",json=u)
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        r=c.post(path+"/exercises",json={"skill":"energy","level":1},headers=h)
        assert r.status_code==201
        assert c.post(path+"/exercises/"+r.json()["id"]+"/hint",headers=h).status_code==200
        assert c.delete(path+"/history",headers=h).json()=={"deleted":1}
