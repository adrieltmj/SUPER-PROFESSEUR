import hashlib
import sqlite3
import pytest
from super_professeur import professor_infinity_updates as u

def stage(r, version, blob):
    r.stage(version, blob, expected_sha256=hashlib.sha256(blob).hexdigest())

@pytest.fixture
def registry(tmp_path):
    r=u.Registry(tmp_path/"releases.sqlite")
    stage(r,"1.0",b"stable fixture")
    stage(r,"1.1",b"candidate fixture")
    r.bootstrap("1.0",health_confirmed=True)
    return r

def test_pending_recovery_survives_restart(registry):
    registry.activate("1.1",approved=True)
    assert registry.status()["pending"]
    assert registry.active_bundle()["bundle"]==b"candidate fixture"
    reopened=u.Registry(registry.path)
    assert reopened.recover_pending()
    assert reopened.active_bundle()["version"]=="1.0"
    assert not reopened.recover_pending()

def test_confirmation_persists(registry):
    registry.activate("1.1",approved=True)
    registry.confirm("1.1",health_confirmed=True)
    reopened=u.Registry(registry.path)
    assert not reopened.recover_pending()
    assert reopened.status()["stable"]=="1.1"
    assert reopened.active_bundle()["version"]=="1.1"

def test_manual_return_to_retained_release(registry):
    registry.activate("1.1",approved=True)
    registry.confirm("1.1",health_confirmed=True)
    registry.activate("1.0",approved=True)
    registry.confirm("1.0",health_confirmed=True)
    assert registry.status()["stable"]=="1.0"

def test_approval_required(registry):
    with pytest.raises(PermissionError):
        registry.activate("1.1")
    registry.activate("1.1",approved=True)
    with pytest.raises(PermissionError):
        registry.confirm("1.1")
    assert registry.status()["stable"]=="1.0"

def test_pending_blocks_second_activation(registry):
    stage(registry,"1.2",b"third")
    registry.activate("1.1",approved=True)
    with pytest.raises(RuntimeError):
        registry.activate("1.2",approved=True)
    with pytest.raises(RuntimeError):
        registry.confirm("1.2",health_confirmed=True)
    assert registry.status()["active"]=="1.1"

def test_immutable_version(registry):
    stage(registry,"1.0",b"stable fixture")
    with pytest.raises(ValueError):
        stage(registry,"1.0",b"different fixture")

@pytest.mark.parametrize("version",["../bad","/bad","", "a"*65,1])
def test_invalid_version(registry,version):
    with pytest.raises(ValueError):
        stage(registry,version,b"valid")

@pytest.mark.parametrize("blob,digest",[(b"bad","0"*64),(b"","0"*64),(b"ok","bad"),("text","0"*64)])
def test_invalid_bundle(registry,blob,digest):
    with pytest.raises(ValueError):
        registry.stage("2",blob,expected_sha256=digest)
    assert registry.status()["versions"]==["1.0","1.1"]

def test_limits(registry,monkeypatch):
    monkeypatch.setattr(u,"MAX_VERSIONS",2)
    with pytest.raises(ValueError):
        stage(registry,"1.2",b"extra")
    monkeypatch.setattr(u,"MAX_BUNDLE_BYTES",2)
    with pytest.raises(ValueError):
        stage(registry,"1.3",b"too large")

def test_corrupt_candidate_rejected(registry):
    with sqlite3.connect(registry.path) as db:
        db.execute("UPDATE releases SET bundle=? WHERE version=?", (b"corrupt","1.1"))
    with pytest.raises(ValueError):
        registry.activate("1.1",approved=True)
    assert registry.active_bundle()["version"]=="1.0"

def test_corrupt_pending_can_roll_back(registry):
    registry.activate("1.1",approved=True)
    with sqlite3.connect(registry.path) as db:
        db.execute("UPDATE releases SET bundle=? WHERE version=?", (b"corrupt","1.1"))
    with pytest.raises(ValueError):
        registry.confirm("1.1",health_confirmed=True)
    assert registry.recover_pending()
    assert registry.active_bundle()["version"]=="1.0"

def test_uninitialized_registry(tmp_path):
    r=u.Registry(tmp_path/"fresh.sqlite")
    assert not r.recover_pending()
    with pytest.raises(RuntimeError):
        r.active_bundle()
    stage(r,"1",b"initial")
    with pytest.raises(PermissionError):
        r.bootstrap("1")
    with pytest.raises(RuntimeError):
        r.activate("1",approved=True)
    assert r.status()["active"] is None

def test_no_qualification_claim(registry):
    assert not registry.status()["signature_verified"]
    assert not registry.status()["installer_integrated"]
