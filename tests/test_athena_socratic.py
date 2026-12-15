import pytest
from super_professeur.athena_socratic import Socratic,project,DAY
from super_professeur.storage import Store

@pytest.fixture
def setup(tmp_path):
    s=Store(str(tmp_path/"s.db"));s.initialize()
    with s.connect() as db:
        db.executemany("INSERT INTO users(id,username,password_hash,created_at) VALUES(?,?,?,0)",[(1,"one","x"),(2,"two","x")])
    clock=[100]
    draws=iter([1,2,3])
    engine=Socratic(s,clock=lambda:clock[0],draw=lambda n:next(draws))
    engine.initialize()
    return engine,clock

def test_flow(setup):
    e,now=setup
    p=e.start(1,"journey");i=p["id"]
    assert p["step"]==1 and "expected" not in p
    with pytest.raises(LookupError):e.get(2,i)
    e.hint(1,i)
    assert e.answer(1,i,"3")["correct"]
    assert not e.answer(1,i,"0")["correct"]
    assert e.answer(1,i,"6")["correct"]
    stages,t=project("journey",3,4,5)
    p=e.answer(1,i,stages[2]["expected"])["next"]
    assert p["phase"]=="review_wait" and p["question"] is None
    with pytest.raises(ValueError):e.answer(1,i,t["expected"])
    now[0]+=DAY
    assert e.get(1,i)["phase"]=="transfer"
    with pytest.raises(ValueError):e.hint(1,i)
    p=e.answer(1,i,t["expected"])["next"]
    assert p["transfer_correct"] and p["guided_first_try_without_hint"]==1
    with pytest.raises(ValueError):e.answer(1,i,t["expected"])
    assert e.clear(2)==0 and e.clear(1)==1

def test_three_attempts(setup):
    e,_=setup
    i=e.start(1,"circuit")["id"]
    for _ in range(2):
        r=e.answer(1,i,"0")
        assert "expected" not in r and r["next"]["step"]==1
    r=e.answer(1,i,"0")
    assert r["expected"]=="7" and r["next"]["step"]==2

def test_models():
    s,t=project("circuit",2,3,4)
    assert [x["expected"] for x in s]==["5","4","80"] and t["expected"]=="10/3"
    s,t=project("measurement",2,3,4)
    assert [x["expected"] for x in s]==["16/3","7","4"] and t["expected"]=="13/3"

def test_api(tmp_path):
    from fastapi.testclient import TestClient
    from super_professeur.main import create_app
    from super_professeur.config import Settings
    with TestClient(create_app(Settings(database=str(tmp_path/"api.db")))) as c:
        p="/v3/athena/projects"
        assert c.post(p,json={"kind":"journey"}).status_code==401
        u={"username":"student","password":"long-test-password"}
        c.post("/auth/register",json=u)
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        r=c.post(p,json={"kind":"measurement"},headers=h)
        assert r.status_code==201
        assert c.get(p+"/"+r.json()["id"],headers=h).json()["phase"]=="guided"
        assert c.delete(p,headers=h).json()=={"deleted":1}
