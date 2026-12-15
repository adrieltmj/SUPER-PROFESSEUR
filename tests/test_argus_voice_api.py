from fastapi.testclient import TestClient
from super_professeur.main import create_app
from super_professeur.config import Settings

def test_voice_turn(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"db.sqlite")))) as c:
        path="/v3/athena/tutor/voice-turn"
        body={"text":"indice","goal":"kinetic_energy","inputs":{"mass":"2","velocity":"3"},"confirmed":True}
        assert c.post(path,json=body).status_code==401
        u={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=u).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        r=c.post(path,json=body,headers=h)
        assert r.status_code==200 and r.json()["tutor"]["answer"] is None
        assert c.post(path,json=body|{"confirmed":False},headers=h).status_code==422
