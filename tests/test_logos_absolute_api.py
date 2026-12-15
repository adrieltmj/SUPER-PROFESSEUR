from fastapi.testclient import TestClient
from super_professeur.main import create_app
from super_professeur.config import Settings

def test_absolute_routes(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"db.sqlite")))) as c:
        path="/v3/logos/polynomial/bezout"
        body={"left":["-1","0","1"],"right":["-1","1"]}
        assert c.post(path,json=body).status_code==401
        u={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=u).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        r=c.post(path,json=body,headers=h)
        assert r.status_code==200 and r.json()["gcd"]==["-1","1"]
        r=c.post("/v3/logos/dimension-plan",headers=h,json={"inputs":{"a":{"value":"2","dimension":[1,0,0,0]},"b":{"value":"3","dimension":[0,1,0,0]}},"steps":[{"id":"c","operation":"add","left":"a","right":"b"}],"output":"c"})
        assert r.status_code==422
