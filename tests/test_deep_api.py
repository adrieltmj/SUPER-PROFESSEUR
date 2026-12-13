from fastapi.testclient import TestClient
from super_professeur.main import create_app
from super_professeur.config import Settings

def test_proof_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"api.sqlite3")))) as c:
        path="/v1/sapiens/logic/proof"
        body={"premises":["P",["implies","P","Q"]],"conclusion":"Q","steps":[{"rule":"modus_ponens","refs":[0,1],"expression":"Q"}]}
        assert c.post(path,json=body).status_code==401
        p={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=p).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=p).json()["access_token"]}
        r=c.post(path,headers=h,json=body)
        assert r.status_code==200 and r.json()["verified"]
        r=c.post("/v1/sapiens/logic/consistency",headers=h,json={"premises":["P",["not","P"]]})
        assert r.json()["status"]=="inconsistent"
