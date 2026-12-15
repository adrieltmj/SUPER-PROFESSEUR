from fastapi.testclient import TestClient
from super_professeur.main import create_app
from super_professeur.config import Settings

def test_catalog_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"db.sqlite")))) as c:
        root="/v3/alexandria/catalog"
        assert c.get(root+"/manifest").status_code==401
        u={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=u).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        r=c.get(root+"/manifest",headers=h)
        assert r.status_code==200 and r.json()["original_notes"]==48
        r=c.get(root+"/notes",params={"q":"rendement","domain":"industrie"},headers=h)
        assert r.status_code==200 and r.json()["results"][0]["id"]=="alex-pro-efficiency"
        assert not r.json()["scientific_claim_verified"]
