import pytest
from super_professeur import runpod_g6_operator as op

def target():
    return {"id":op.POD,"name":op.NAME,"status":"EXITED","locked":False,"cost":0.59,
            "gpu":{"id":"NVIDIA A40","count":1},"mounts":{"persistent":{"path":"/workspace","size":100}}}

def test_exact_retained_pod_policy():
    op.policy(target(),30)
    for change in ({"id":"other"},{"name":"other"},{"status":"RUNNING"},{"cost":0.60},
                   {"mounts":{"persistent":{"path":"/workspace","size":99}}}):
        with pytest.raises(ValueError):
            op.policy({**target(),**change},30)

def test_g6_transfer_failure_stops_retained_pod(monkeypatch,tmp_path):
    events=[]
    monkeypatch.setattr(op,"api",lambda id:target())
    monkeypatch.setattr(op,"start_guarded",lambda id,*a,**k:events.append(("start",id)) or {"stopAt":"verified"})
    monkeypatch.setattr(op,"ready",lambda *a,**k:None)
    def fail(*a,**k):raise RuntimeError("transfer failure")
    monkeypatch.setattr(op,"send",fail)
    monkeypatch.setattr(op,"stop_with_retry",lambda id:events.append(("stop",id)))
    with pytest.raises(RuntimeError,match="transfer failure"):
        op.execute(b"bundle",tmp_path/"report.xml")
    assert events==[("start",op.POD),("stop",op.POD)]


def test_bundle_includes_bounded_worker(monkeypatch):
    import io
    import tarfile
    sha="a"*40
    calls=[]
    def git(args,**kwargs):
        calls.append(args)
        if args[1]=="rev-parse":return sha+"\n"
        if args[1]=="status":return ""
        return b"source"
    monkeypatch.setattr(op.subprocess,"check_output",git)
    data=op.bundle(sha)
    assert "scripts/runpod_g6_worker.sh" in calls[-1]
    with tarfile.open(fileobj=io.BytesIO(data),mode="r:gz") as archive:
        assert archive.getnames()==["source.tar.gz"]

def test_worker_failure_reports_log_and_stops(monkeypatch,tmp_path,capsys):
    events=[]
    def call(command,**kwargs):
        if command[0]=="tail":return "Import failed"
        if command[-1].endswith("/exit_code"):return "1"
        return ""
    monkeypatch.setattr(op,"api",lambda id:target())
    monkeypatch.setattr(op,"remote",call)
    monkeypatch.setattr(op,"start_guarded",lambda *a,**k:{"stopAt":"verified"})
    monkeypatch.setattr(op,"ready",lambda *a,**k:None)
    monkeypatch.setattr(op,"send",lambda *a,**k:None)
    monkeypatch.setattr(op,"stop_with_retry",lambda id:events.append(id))
    with pytest.raises(RuntimeError,match="G6 test failed"):
        op.execute(b"bundle",tmp_path/"report.xml")
    assert events==[op.POD]
    assert "Import failed" in capsys.readouterr().out
