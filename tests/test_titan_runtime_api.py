from fastapi.testclient import TestClient
from super_professeur.main import create_app
from super_professeur.config import Settings

def test_runtime_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"api.db")))) as c:
        root="/v3/titan"
        assert c.get(root+"/runtime").status_code==401
        u={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=u).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        r=c.get(root+"/runtime",headers=h)
        assert r.status_code==200 and not r.json()["hardware"]["gpu_probe_performed"]
        r=c.post(root+"/offline/explain",json={"goal":"linear_equation","inputs":{"a":"2","b":"3","c":"9"},"mode":"worked_example"},headers=h)
        assert r.status_code==200 and r.json()["lesson"]["answer"]=="3"
        assert not r.json()["network_used"]
        assert c.post(root+"/offline/calculate",json={"tasks":[{"tool":"unknown","inputs":{}}]},headers=h).status_code==422
