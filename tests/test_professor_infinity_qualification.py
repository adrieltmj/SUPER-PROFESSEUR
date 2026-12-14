import json
import pytest
from super_professeur import professor_infinity_qualification as q

SHA="a"*40
OTHER="b"*40
DIGEST="c"*64

def report():
    return {"schema_version":1,"commit":SHA,"checks":{}}

def complete():
    r=report()
    r["checks"]={k:{"status":"pass","commit":SHA,"artifact_sha256":DIGEST} for k in q.REQUIRED}
    return r

def test_missing_all_blocks():
    result=q.evaluate(report(),SHA)
    assert len(result["blockers"])==17
    assert result["reported_passes"]==0
    assert result["status"]=="blocked"
    assert not result["publication_authorized"]

def test_complete_still_requires_manual_review():
    r=q.evaluate(complete(),SHA)
    assert r["reported_evidence_complete"]
    assert r["reported_passes"]==17
    assert r["status"]=="manual_review_required"
    assert not r["publication_authorized"] and not r["evidence_authentication_performed"]

@pytest.mark.parametrize("state",["fail","pending"])
def test_fail_or_pending_blocks(state):
    r=complete()
    r["checks"]["security"]["status"]=state
    if state=="pending":
        r["checks"]["security"]["artifact_sha256"]=None
    result=q.evaluate(r,SHA)
    assert not result["reported_evidence_complete"]
    assert result["blockers"]["security"]==("failed" if state=="fail" else "pending")

def test_wrong_commit():
    with pytest.raises(ValueError):
        q.evaluate(complete(),OTHER)
    r=complete()
    r["checks"]["security"]["commit"]=OTHER
    with pytest.raises(ValueError):
        q.evaluate(r,SHA)

@pytest.mark.parametrize("digest",[None,"bad","C"*64,1])
def test_digest_required(digest):
    r=complete()
    r["checks"]["security"]["artifact_sha256"]=digest
    with pytest.raises(ValueError):
        q.evaluate(r,SHA)

@pytest.mark.parametrize("value",[True,2,"1"])
def test_schema_version(value):
    r=report()
    r["schema_version"]=value
    with pytest.raises(ValueError):
        q.evaluate(r,SHA)

def test_unknown_check():
    r=report()
    r["checks"]["extra"]={}
    with pytest.raises(ValueError):
        q.evaluate(r,SHA)

def test_null_record_rejected():
    r=report()
    r["checks"]["security"]=None
    with pytest.raises(ValueError):
        q.evaluate(r,SHA)

def test_duplicate_json_rejected(tmp_path):
    p=tmp_path/"report.json"
    p.write_text('{"checks":{},"checks":{}}')
    with pytest.raises(ValueError):
        q.load_report(p)

def test_size_limit(tmp_path):
    p=tmp_path/"report.json"
    p.write_bytes(b" "* (q.MAX_REPORT_BYTES+1))
    with pytest.raises(ValueError):
        q.load_report(p)

def test_cli_blocked(capsys):
    assert q.main(["--commit",SHA])==1
    assert json.loads(capsys.readouterr().out)["status"]=="blocked"

def test_cli_complete_not_authorized(tmp_path,capsys):
    p=tmp_path/"evidence.json"
    p.write_text(json.dumps(complete()))
    assert q.main(["--commit",SHA,"--report",str(p)])==0
    assert not json.loads(capsys.readouterr().out)["publication_authorized"]
