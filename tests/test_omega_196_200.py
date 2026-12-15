import pytest
from fastapi.testclient import TestClient
from super_professeur.main import create_app
from super_professeur.config import Settings
from super_professeur.storage import Store
from super_professeur.auth import Auth,AuthError
from super_professeur.titan_backup import backup
from super_professeur.omega_backup_manifest import manifest,restore_authenticated
from super_professeur.omega_release import checklist,REQUIRED

def test_validation_privacy(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"db.sqlite")))) as c:
        secret="private"
        r=c.post("/auth/register",json={"username":"user","password":secret})
        assert r.status_code==422 and secret not in r.text
        assert "input" not in r.json() and r.headers["cache-control"]=="no-store"
        assert r.headers["referrer-policy"]=="no-referrer"
        assert c.get("/atelier").headers["permissions-policy"]=="camera=(), microphone=(), geolocation=()"

def test_backup(tmp_path):
    db=tmp_path/"db.sqlite";s=Store(str(db));s.initialize()
    auth=Auth(s,3600);auth.register("student","long-test-password")
    token=auth.login("student","long-test-password")
    snap=tmp_path/"backup.sqlite";backup(db,snap)
    key=b"k"*32;r=manifest(snap,key)
    target=tmp_path/"restore.sqlite"
    with pytest.raises(ValueError):restore_authenticated(snap,target,r,b"x"*32)
    assert not target.exists()
    restored=restore_authenticated(snap,target,r,key)
    assert restored["sessions_revoked"] and restored["manifest_authenticated"] and not restored["encrypted"]
    a=Auth(Store(str(target)),3600)
    with pytest.raises(AuthError):a.resolve(token)
    assert a.login("student","long-test-password")
    with pytest.raises(FileExistsError):restore_authenticated(snap,target,r,key)

def test_release_gate():
    c="a"*40;r=checklist(c,{})
    assert r["declared_passed"]==0 and not r["publication_authorized"]
    e={k:{"status":"passed","commit":c,"reference":"operator declaration"} for k in REQUIRED}
    r=checklist(c,e)
    assert r["all_declarations_passed"] and not r["external_evidence_verified"] and not r["publication_authorized"]
    e[REQUIRED[0]]["commit"]="b"*40
    with pytest.raises(ValueError):checklist(c,e)

def test_config(monkeypatch):
    monkeypatch.setenv("SP_MAX_REQUEST_BYTES","32768")
    assert Settings.from_env().max_request_bytes==32768
