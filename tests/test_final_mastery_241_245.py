import pytest
from fastapi.testclient import TestClient
from super_professeur.athena_supreme import Supreme,exercise,grade,DAY
from super_professeur.storage import Store
from super_professeur.auth import Auth
from super_professeur.main import create_app
from super_professeur.config import Settings

def test_design_and_critical():
    t=exercise("design",2,True)
    assert grade(t,dict(zip("abcdef",["4","6","8","4","4","12"])))["correct"]
    assert not grade(t,dict(zip("abcdef",["4","6","8","8","6","4"])))["correct"]
    assert grade(exercise("critical",3,True),{"mean":"7","correction":"1"})["correct"]

def test_delayed_cross_context(tmp_path):
    s=Store(str(tmp_path/"db.sqlite"));s.initialize()
    auth=Auth(s,3600);auth.register("student","long-test-password");auth.register("other","long-test-password")
    u=auth.resolve(auth.login("student","long-test-password"))["id"]
    v=auth.resolve(auth.login("other","long-test-password"))["id"]
    now=[100000];e=Supreme(s,clock=lambda:now[0],draw=lambda n:0);e.initialize()
    p=e.start(u,"proportionality");ident=p["id"]
    assert "objets" in p["question"] and "reference" not in p
    with pytest.raises(LookupError):e.get(v,ident)
    with pytest.raises(ValueError):e.start(u,"proportionality")
    r=e.submit(u,ident,{"rate":"2","result":"10"})
    assert r["correct"] and r["next"]["question"] is None
    with pytest.raises(ValueError):e.submit(u,ident,{"rate":"3","result":"21"})
    now[0]+=DAY
    assert "appareil" in e.get(u,ident)["question"]
    with pytest.raises(ValueError):e.hint(u,ident)
    assert e.submit(u,ident,{"rate":"3","result":"21"})["correct"]
    assert e.profile(u)["skills"][0]["independent_pairs_correct"]==1
    assert e.profile(u)["skills"][0]["signal"]=="practice_needed"
    assert sum(x["minutes"] for x in e.plan(u,30)["activities"])==30
    assert e.clear(u)==1

def test_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"db.sqlite")))) as c:
        root="/v3/athena/supreme"
        assert c.get(root+"/profile").status_code==401
        u={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=u).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        r=c.post(root+"/practice",json={"skill":"critical"},headers=h)
        assert r.status_code==201
        ident=r.json()["id"]
        assert c.post(root+"/practice/"+ident+"/hint",headers=h).json()["assisted"]
        assert c.get(root+"/plan",headers=h).status_code==200
        assert c.delete(root+"/history",headers=h).json()["deleted"]==1
