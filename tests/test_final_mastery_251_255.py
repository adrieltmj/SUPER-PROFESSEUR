import pytest
from fastapi.testclient import TestClient
from super_professeur.main import create_app
from super_professeur.config import Settings
from super_professeur.aegis_vault import Vault,key_from_hex
from super_professeur.aegis_recovery_drill import rehearse
from super_professeur.storage import Store
from super_professeur.auth import Auth,AuthError

KEY="ab"*32
def test_vault(tmp_path):
    s=Store(str(tmp_path/"db.sqlite"));s.initialize()
    auth=Auth(s,3600);auth.register("student","long-test-password");auth.register("other","long-test-password")
    owner=auth.resolve(auth.login("student","long-test-password"))["id"]
    other=auth.resolve(auth.login("other","long-test-password"))["id"]
    v=Vault(s,key_from_hex(KEY));v.initialize()
    r=v.create(owner,"Secret title","private contents 12345");ident=r["id"]
    with s.connect() as db:
        row=db.execute("SELECT nonce,ciphertext FROM aegis_vault").fetchone()
        assert b"private contents 12345" not in row["ciphertext"] and len(row["nonce"])==12
    assert v.get(owner,ident)["text"]=="private contents 12345"
    assert "title" not in v.list(owner)["notes"][0]
    with pytest.raises(LookupError):v.get(other,ident)
    with pytest.raises(RuntimeError):Vault(s,b"x"*32).get(owner,ident)
    with pytest.raises(ValueError):v.update(owner,ident,"new","changed",2)
    assert v.update(owner,ident,"new","changed",1)["revision"]==2
    assert rehearse(s.path,b"c"*32,allow_backup=True)["sessions_revoked"]
    assert auth.resolve(auth.login("student","long-test-password"))["id"]==owner
    assert v.delete(owner,ident,2)["deleted"]
    with pytest.raises(ValueError):key_from_hex("bad")

def test_password(tmp_path):
    s=Store(str(tmp_path/"db.sqlite"));s.initialize();a=Auth(s,3600)
    a.register("student","long-test-password");t=a.login("student","long-test-password");t2=a.login("student","long-test-password")
    owner=a.resolve(t)["id"]
    with pytest.raises(AuthError):a.change_password(owner,t,"wrong-password-123","new-long-password")
    assert a.change_password(owner,t,"long-test-password","new-long-password")["sessions_revoked"]==2
    for old in (t,t2):
        with pytest.raises(AuthError):a.resolve(old)
    with pytest.raises(AuthError):a.login("student","long-test-password")
    new=a.login("student","new-long-password");assert a.revoke_all(owner,new)["sessions_revoked"]==1

def test_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"db.sqlite"),vault_key_hex=KEY))) as c:
        root="/v3/aegis";u={"username":"student","password":"long-test-password"}
        assert c.get(root+"/vault").status_code==401
        assert c.post("/auth/register",json=u).status_code==201
        t=c.post("/auth/login",json=u).json()["access_token"];h={"Authorization":"Bearer "+t}
        r=c.post(root+"/vault",json={"title":"note","text":"<script>alert(1)</script>"},headers=h)
        assert r.status_code==201
        assert c.get(root+"/vault/"+r.json()["id"],headers=h).json()["text"]=="<script>alert(1)</script>"
        assert c.get(root+"/vault/status",headers=h).json()["whole_database_encrypted"] is False
        assert c.get("/me",headers=[("Authorization","Bearer "+t),("Authorization","Bearer "+t)]).status_code==400
        assert c.post(root+"/password/change",json={"current_password":u["password"],"new_password":"new-long-password"},headers=h).status_code==200
        assert c.get("/me",headers=h).status_code==401

def test_disabled(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"db.sqlite")))) as c:
        u={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=u).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        assert c.get("/v3/aegis/vault",headers=h).status_code==503
