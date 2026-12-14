import hashlib
import json
import pytest
from super_professeur import runpod_diagnostic_operator as op

def test_balanced_bounds():
    op.bounds(0,12);op.bounds(108,12)
    for a,b in ((1,12),(0,1),(120,12),(-12,12),(0,True)):
        with pytest.raises(ValueError):op.bounds(a,b)

def test_stop_on_transfer_failure(monkeypatch,tmp_path):
    events=[]
    monkeypatch.setattr(op,"diagnostic_rows",lambda:[])
    monkeypatch.setattr(op,"api",lambda id:{})
    monkeypatch.setattr(op,"policy",lambda *a:None)
    monkeypatch.setattr(op,"start_guarded",lambda *a,**k:{"stopAt":"verified"})
    monkeypatch.setattr(op,"ready",lambda *a,**k:None)
    def fail(*a,**k):raise RuntimeError("transfer failure")
    monkeypatch.setattr(op,"send",fail)
    monkeypatch.setattr(op,"stop_with_retry",lambda id:events.append(id))
    with pytest.raises(RuntimeError,match="transfer failure"):
        op.execute(b"bundle",tmp_path/"out",0,12)
    assert events==[op.POD] and not (tmp_path/"out").exists()

def test_result_commitments():
    rows=[{"id":str(i),"prompt":"fixture"} for i in range(120)]
    b=json.dumps({r["id"]:"" for r in rows[:12]}).encode()
    report={"question_file_sha256":op.questions_sha(rows),"inference_questions_digest":op.digest(rows),
            "base_parameter_sha256":op.BASE_SHA,"adapter_manifest_sha256":op.MANIFEST_SHA,
            "adapter_parameter_sha256":op.ADAPTER_SHA,"mode":op.MODE,"total_cases":120,
            "offset":0,"end":12,"cases":12,
            "base_predictions_sha256":hashlib.sha256(b).hexdigest(),
            "candidate_predictions_sha256":hashlib.sha256(b).hexdigest(),
            "training_performed":False,"answer_key_loaded":False,"external_validation":False,"automatic_promotion":False}
    op.validate_result(report,b,b,rows,0,12)
    with pytest.raises(ValueError,match="commitment"):op.validate_result(report,b,b+b" ",rows,0,12)
    with pytest.raises(ValueError,match="commitment"):op.validate_result(report,b,b,rows,12,12)


def test_transient_read_retries_without_restart(monkeypatch):
    from urllib.error import URLError,HTTPError
    monkeypatch.setattr(op.time,"sleep",lambda s:None)
    calls=[]
    def read(command):
        calls.append(command)
        if len(calls)==1:raise URLError(ConnectionResetError(104,"reset"))
        return "0"
    assert op.read_retry(read,["status"],op.time.monotonic()+120)=="0"
    assert calls==[["status"],["status"]]
    def denied(command):raise HTTPError("https://example.invalid",401,"denied",None,None)
    with pytest.raises(HTTPError):op.read_retry(denied,["status"],op.time.monotonic()+120)
    with pytest.raises(RuntimeError,match="deadline"):
        op.read_retry(read,["status"],op.time.monotonic()+1)

def test_recovery_path():
    root="/workspace/super-professeur-diagnostic-"+"a"*32
    assert op.recovery_path(root)==root
    for x in ("../x",root+"/extra","/workspace/other"):
        with pytest.raises(ValueError):op.recovery_path(x)

def test_recovery_avoids_new_inference(monkeypatch,tmp_path):
    events=[]
    root="/workspace/super-professeur-diagnostic-"+"a"*32
    monkeypatch.setattr(op,"diagnostic_rows",lambda:[])
    monkeypatch.setattr(op,"api",lambda id:{})
    monkeypatch.setattr(op,"policy",lambda *a:None)
    monkeypatch.setattr(op,"start_guarded",lambda *a,**k:{"stopAt":"verified"})
    monkeypatch.setattr(op,"ready",lambda *a,**k:None)
    monkeypatch.setattr(op,"remote",lambda *a,**k:"complete")
    monkeypatch.setattr(op,"send",lambda *a,**k:pytest.fail("Must not send or launch"))
    monkeypatch.setattr(op,"save_result",lambda call,r,*a:events.append(r) or r)
    monkeypatch.setattr(op,"stop_with_retry",lambda id:events.append(id))
    assert op.execute(b"bundle",tmp_path/"out",48,72,recover_root=root)==root
    assert events==[root,op.POD]
