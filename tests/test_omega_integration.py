import pytest
from super_professeur.omega_integration import execute
class Private:
    def vector_search(self,owner,query,limit=10):return [{"owner":owner,"excerpt":query}]
    def get(self,owner,ident):return {"owner":owner,"id":ident}
    def profile(self,owner):return {"owner":owner}
def run(steps):
    p=Private()
    return execute(steps,owner=7,documents=p,review=p,athena=p)
def test_chain():
    r=run([{"id":"solve","tool":"linear-system","inputs":{"matrix":[["2"]],"vector":["8"]}},
           {"id":"multiply","tool":"arithmetic","inputs":{"operation":"multiply","a":{"$ref":"solve.particular_solution.0"},"b":"3"}}])
    assert r["status"]=="completed"
    assert r["trace"][1]["result"]["result"]=="12"
    assert not r["scientific_claim_verified"]
def test_private_scope():
    r=run([{"id":"read","tool":"literature","inputs":{"query":"energy"}},
           {"id":"bad","tool":"arithmetic","inputs":{"operation":"add","a":{"$ref":"read.0.owner"},"b":"2"}}])
    assert r["trace"][0]["result"][0]["owner"]==7
    assert r["status"]=="stopped"
def test_bad():
    with pytest.raises(ValueError):run([{"id":"x","tool":"shell","inputs":{}}])
    assert run([{"id":"x","tool":"arithmetic","inputs":{"operation":"divide","a":"1","b":"0"}}])["status"]=="stopped"
def test_api(tmp_path):
    from fastapi.testclient import TestClient
    from super_professeur.main import create_app
    from super_professeur.config import Settings
    with TestClient(create_app(Settings(database=str(tmp_path/"api.db")))) as c:
        path="/v3/omega/execute"
        p={"steps":[{"id":"profile","tool":"learning-profile","inputs":{}}]}
        assert c.post(path,json=p).status_code==401
        u={"username":"student","password":"long-test-password"}
        c.post("/auth/register",json=u)
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        r=c.post(path,json=p,headers=h)
        assert r.status_code==200 and r.json()["trace"][0]["engine"]=="ATHENA"
