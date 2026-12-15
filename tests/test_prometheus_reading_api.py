from fastapi.testclient import TestClient
from super_professeur.main import create_app
from super_professeur.config import Settings

def test_reading_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"db.sqlite")))) as c:
        root="/v3/research/documents"
        q={"doi":"10.1234/reading","q":"thermal"}
        assert c.get(root+"/reading",params=q).status_code==401
        u={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=u).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        data={"doi":"10.1234/reading","title":"Reading","text":"Methods\nThermal test.\nResults\nlength = 1 m","license":"operator-owned","attribution":"Author","rights_confirmed":True}
        assert c.post(root,json=data,headers=h).status_code==201
        r=c.get(root+"/reading",params=q,headers=h)
        assert r.status_code==200 and r.json()["sections_matched"]==["methods"]
        r=c.get(root+"/measurements",params={"doi":q["doi"]},headers=h)
        assert r.status_code==200 and r.json()["measurements"][0]["uncertainty"] is None
        assert c.get(root+"/measurement-compare",params={"left":q["doi"],"right":q["doi"],"left_start":0,"right_start":0},headers=h).status_code==422
