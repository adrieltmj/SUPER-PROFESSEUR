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
