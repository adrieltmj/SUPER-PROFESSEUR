from fastapi.testclient import TestClient
from super_professeur.main import create_app
from super_professeur.config import Settings

def test_freshness_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"db.sqlite")))) as c:
        path="/v3/research/evolution/watch"
        assert c.get(path).status_code==401
        u={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=u).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        doc={"doi":"10.1234/watch","title":"Watch","text":"Old","license":"operator-owned","attribution":"Author","rights_confirmed":True}
        assert c.post("/v3/research/documents",json=doc,headers=h).status_code==201
        r=c.post(path,json={"doi":doc["doi"],"days":1},headers=h)
        assert r.status_code==201
        old=r.json()
        r=c.post("/v3/research/documents",json=doc|{"text":"Updated"},headers=h)
        assert r.status_code==201
        assert c.get(path,headers=h).json()["items"][0]["status"]=="source_changed"
        payload={"doi":doc["doi"],"expected_watch_sha256":old["watch_sha256"],"expected_document_sha256":old["document_sha256"]}
        assert c.post(path+"/refresh",json=payload,headers=h).status_code==409
        payload["expected_document_sha256"]=r.json()["sha256"]
        assert c.post(path+"/refresh",json=payload,headers=h).status_code==200
        assert c.delete(path,params={"doi":doc["doi"]},headers=h).status_code==200
        assert c.get(path,headers=h).json()["items"]==[]
