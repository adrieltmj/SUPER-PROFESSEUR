import pytest
from super_professeur.athena_master import task,Master,MODULES
from super_professeur.athena_adaptive import Athena
from super_professeur.storage import Store
from super_professeur.auth import Auth
from super_professeur.main import create_app
from super_professeur.config import Settings
from fastapi.testclient import TestClient

@pytest.mark.parametrize("module",list(MODULES))
@pytest.mark.parametrize("level",[1,2])
def test_generated_task(module,level):
    r=task(module,level,2,3)
    assert set(r["answers"])==set(r["units"])
    assert len(r["answers"])>=2 and r["hints"]

def test_private_attempts(tmp_path):
    store=Store(str(tmp_path/"db.sqlite"));store.initialize()
    auth=Auth(store,3600)
    for name in ("student","other"):auth.register(name,"long-test-password")
    owner=auth.resolve(auth.login("student","long-test-password"))["id"]
    other=auth.resolve(auth.login("other","long-test-password"))["id"]
    now=[1000];athena=Athena(store,clock=lambda:now[0]);athena.initialize()
    m=Master(store,athena,clock=lambda:now[0],draw=lambda n:0);m.initialize()
    assert m.plan(owner,"university")["activities"][0]["foundation_skill"]=="arithmetic"
    r=m.issue(owner,"mechanics",1)
    assert "answers" not in r and "hints" not in r
    with pytest.raises(LookupError):m.hint(other,r["id"])
    assert m.hint(owner,r["id"])["assisted"]
    result=m.submit(owner,r["id"],task("mechanics",1,2,2)["answers"])
    assert result["correct"] and result["assisted"]
    with pytest.raises(LookupError):m.submit(owner,r["id"],task("mechanics",1,2,2)["answers"])
    assert next(r for r in m.profile(owner)["modules"] if r["module"]=="mechanics")["unaided_correct"]==0
    r=m.issue(owner,"mechanics",1);now[0]+=1800
    with pytest.raises(LookupError):m.hint(owner,r["id"])
    assert m.clear(other)==0 and m.clear(owner)==2

def test_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"db.sqlite")))) as c:
        path="/v3/athena/master"
        assert c.get(path+"/profile").status_code==401
        u={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=u).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        r=c.post(path+"/tasks",json={"module":"calculus","level":1},headers=h)
        assert r.status_code==201 and "answers" not in r.json()
        ident=r.json()["id"]
        assert c.get(path+"/tasks/"+ident+"/hint",headers=h).json()["assisted"]
        r=c.post(path+"/tasks/"+ident+"/submit",json={"answers":{"derivative":"0","integral":"0"}},headers=h)
        assert r.status_code==200 and not r.json()["correct"] and r.json()["assisted"]
        assert c.delete(path+"/history",headers=h).json()["deleted"]==1
