from fastapi.testclient import TestClient
from super_professeur.main import create_app
from super_professeur.config import Settings

def test_human_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"api.db")))) as c:
        root="/v3/athena/human"
        assert c.get(root+"/course").status_code==401
        u={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=u).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        r=c.get(root+"/course",params={"track":"physics"},headers=h)
        assert r.status_code==200 and len(r.json()["modules"])==4
        assert c.post(root+"/autonomy",json={"project_ids":["missing"]},headers=h).status_code==404
        proof={"initial":["2","3","9"],"answer":"3","steps":[{"operation":"add_both","value":"-3","state":["2","0","6"]},{"operation":"divide_both","value":"2","state":["1","0","3"]}]}
        r=c.post(root+"/reasoning",json=proof,headers=h)
        assert r.status_code==200 and r.json()["reasoning_certificate_complete"]
        r=c.post(root+"/workshop",json={"length":"100","width":"50","height":"20","density":"1000"},headers=h)
        assert r.status_code==200 and r.json()["reference"]["mass_kg"]=="1/10"
