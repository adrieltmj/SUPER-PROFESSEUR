from fastapi.testclient import TestClient
from super_professeur.main import create_app
from super_professeur.config import Settings

def test_tutor_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"api.db")))) as c:
        root="/v3/athena/tutor"
        assert c.get(root+"/plan").status_code==401
        u={"username":"student","password":"long-test-password"}
        c.post("/auth/register",json=u)
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        r=c.get(root+"/plan",headers=h)
        assert r.status_code==200 and sum(x["minutes"] for x in r.json()["activities"])==20
        data={"goal":"kinetic_energy","inputs":{"mass":"2","velocity":"3"}}
        r=c.post(root+"/explain",json=data,headers=h)
        assert r.status_code==200 and r.json()["answer"] is None
        assert c.post(root+"/transcript",json={"text":"test"},headers=h).status_code==422
        assert c.get(root+"/document",params={"doi":"10.1234/missing"},headers=h).status_code==404
        d={"doi":"10.1234/a","title":"Energy","text":"Methods\nMeasured energy.\nResults\nRecorded observations.","license":"CC0-1.0","attribution":"Author","rights_confirmed":True}
        assert c.post("/v3/research/documents",json=d,headers=h).status_code==201
        r=c.get(root+"/document",params={"doi":d["doi"]},headers=h)
        assert r.status_code==200 and len(r.json()["cards"])==2
        other={"username":"other","password":"long-test-password"}
        c.post("/auth/register",json=other)
        h2={"Authorization":"Bearer "+c.post("/auth/login",json=other).json()["access_token"]}
        assert c.get(root+"/document",params={"doi":d["doi"]},headers=h2).status_code==404
