from fastapi.testclient import TestClient
from super_professeur.main import create_app
from super_professeur.config import Settings

def test_strategy_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"db.sqlite")))) as c:
        path="/v3/logos/strategy/solve"
        body={"inputs":{"distance_m":"120","speed_m_s":"6"}}
        assert c.post(path,json=body).status_code==401
        u={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=u).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        r=c.post(path,json=body,headers=h)
        assert r.status_code==200 and r.json()["answer"]=={"value":"20"}
        r=c.post("/v3/logos/strategy/interval",headers=h,json={"inputs":{"distance_m":["10","12"],"speed_m_s":["2","3"]}})
        assert r.status_code==200 and r.json()["minimum"]=="10/3"
