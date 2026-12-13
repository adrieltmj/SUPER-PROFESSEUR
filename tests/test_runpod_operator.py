import io
import hashlib
import tarfile
import zipfile
import pytest
from super_professeur import runpod_operator as op

def test_prepare_bundle_before_paid_start(tmp_path,monkeypatch):
    commit="a"*40
    archive=tmp_path/"v3.zip"
    with zipfile.ZipFile(archive,"w") as z:
        for n in ("report.json","training.json","experimental_adapter.safetensors"):
            z.writestr(n,"sample")
    monkeypatch.setattr(op,"PARENT_ZIP_SHA",hashlib.sha256(archive.read_bytes()).hexdigest())
    def git(args,**kwargs):
        if args[1]=="rev-parse":
            return commit+"\n"
        if args[1]=="status":
            return ""
        if args[1]=="archive":
            return b"tracked source archive"
        raise AssertionError(args)
    monkeypatch.setattr(op.subprocess,"check_output",git)
    data=op.bundle(commit,archive)
    with tarfile.open(fileobj=io.BytesIO(data)) as t:
        assert set(t.getnames())=={"source.tar.gz","parent/report.json","parent/training.json","parent/experimental_adapter.safetensors"}
    with pytest.raises(ValueError,match="reviewed commit"):
        op.bundle("main",archive)
    archive.write_bytes(b"corrupted")
    with pytest.raises(ValueError,match="digest mismatch"):
        op.bundle(commit,archive)

def test_shutdown_on_worker_failure(tmp_path,monkeypatch):
    events=[]
    monkeypatch.setattr(op,"api",lambda *_: {})
    monkeypatch.setattr(op,"check_pod",lambda *_: None)
    monkeypatch.setattr(op,"start_guarded",lambda *_: events.append("lease") or {"stopAt":"verified"})
    monkeypatch.setattr(op,"ready",lambda *_: None)
    def fail(*args):
        events.append("transfer")
        raise RuntimeError("transfer failure")
    monkeypatch.setattr(op,"send",fail)
    monkeypatch.setattr(op,"stop_with_retry",lambda:events.append("stop"))
    with pytest.raises(RuntimeError,match="transfer failure"):
        op.execute(b"data",tmp_path/"report.json")
    assert events==["lease","transfer","stop"]

def test_ambiguous_start_requests_stop(tmp_path,monkeypatch):
    events=[]
    monkeypatch.setattr(op,"api",lambda *_: {})
    monkeypatch.setattr(op,"check_pod",lambda *_: None)
    def fail(*args):
        raise RuntimeError("ambiguous start")
    monkeypatch.setattr(op,"start_guarded",fail)
    monkeypatch.setattr(op,"stop_with_retry",lambda:events.append("stop"))
    with pytest.raises(RuntimeError,match="ambiguous start"):
        op.execute(b"data",tmp_path/"report.json")
    assert events==["stop"]
