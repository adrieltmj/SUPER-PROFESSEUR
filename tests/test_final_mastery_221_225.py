import pytest
from fastapi.testclient import TestClient
from super_professeur.alexandria_grand import library,manifest,search,reading_path,install
from super_professeur.main import create_app
from super_professeur.config import Settings
from super_professeur.knowledge import Knowledge
from super_professeur.storage import Store

def test_catalogue():
    docs,graph=library();r=manifest()
    assert len(docs)==80 and r["added_notes"]==32 and r["all_unreviewed"]
    assert all(d.status=="unreviewed" for d in docs)
    assert r["domains"]["langues"]==2 and not r["training_performed"]
    assert manifest()==r
    path=reading_path("grand-determinant")
    assert [d["id"] for d in path["notes"]]==["alex-rational","grand-matrix","grand-determinant"]
    assert search("déterminant",domain="mathématiques")["results"][0]["id"]=="grand-determinant"
    assert not search("zzzzzzzzzz")["results"]
    with pytest.raises(LookupError):reading_path("missing")

def test_install(tmp_path):
    s=Store(str(tmp_path/"db.sqlite"));s.initialize()
    k=Knowledge(s);k.initialize()
    with pytest.raises(ValueError):install(k)
    install(k,allow_import=True);install(k,allow_import=True)
    assert len(k.latest())==90
    assert not k.search("déterminant",teaching=True)
    assert k.search("déterminant",teaching=False)

def test_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"db.sqlite")))) as c:
        root="/v3/alexandria/grand"
        assert c.get(root+"/manifest").status_code==401
        u={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=u).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        assert c.get(root+"/manifest",headers=h).json()["notes"]==80
        assert c.get(root+"/notes",params={"q":"déterminant"},headers=h).json()["results"]
        assert c.get(root+"/path/grand-determinant",headers=h).status_code==200
        assert c.get(root+"/path/missing",headers=h).status_code==404
