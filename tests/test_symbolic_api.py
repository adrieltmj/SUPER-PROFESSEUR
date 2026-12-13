from fastapi.testclient import TestClient
from super_professeur.main import create_app
from super_professeur.config import Settings

def test_symbolic_end_to_end(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"api.sqlite3")))) as c:
        path="/v1/sapiens/symbolic/quadratic"
        payload={"a":"1","b":"-5","c":"6"}
        assert c.post(path,json=payload).status_code==401
        creds={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=creds).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=creds).json()["access_token"]}
        r=c.post(path,headers=h,json=payload)
        assert r.status_code==200 and r.json()["roots"]==["2","3"]
        r=c.post("/v1/sapiens/symbolic/polynomial",headers=h,json={"operation":"multiply","left":["1","1"],"right":["1","-1"]})
        assert r.json()["coefficients"]==["1","0","-1"]
        r=c.post("/v1/sapiens/symbolic/proof",headers=h,json={"initial":["2","6","14"],"steps":[{"operation":"add_both","value":"-6","state":["2","0","9"]}]})
        assert r.json()["status"]=="invalid_proof"
        assert c.post(path,headers=h,json={"a":"0","b":"1","c":"2"}).status_code==422
        assert c.post("/v1/sapiens/staged-plan",headers=h,json={"topic":"add 2 and 3"}).status_code==503
