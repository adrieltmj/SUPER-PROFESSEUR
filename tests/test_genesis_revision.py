from copy import deepcopy
import pytest
from super_professeur.genesis_discovery import discover
from super_professeur.genesis_revision import propose,score,checksum

def fixture():
    def row(x):return {"x":[str(x)],"y":str(x*x+1)}
    previous=discover({"variables":1,"degree":1,"max_terms":2,"tolerance":"0",
        "observations":{"train":[row(x) for x in range(-5,0)],"validation":[row(x) for x in (0,1)],"test":[row(x) for x in (2,3)]}})
    questions=[{"id":f"q{x}","x":[str(x)]} for x in range(12,20)]
    key={"suite":"fresh","answers":[{"id":q["id"],"y":str(int(q["x"][0])**2+1)} for q in questions]}
    sheet={"suite":"fresh","declared_author":"synthetic fixture","key_sha256":checksum(key),
           "variables":1,"degree":2,"max_terms":2,"tolerance":"0",
           "development":{"train":[row(x) for x in range(4,9)],"validation":[row(x) for x in (9,10,11)]},
           "questions":questions}
    return previous,sheet,key

def test_improved_revision_and_retention():
    old,s,k=fixture();p=propose(old,s)
    assert p["status"]=="revision_proposed"
    assert p["candidate_model"]==[{"powers":[0],"coefficient":"1"},{"powers":[2],"coefficient":"1"}]
    assert set(p["candidate_development_mse"].values())=={"0"}
    assert p["diagnosis"]["cause_established"] is False
    assert not p["prior_test_labels_used_for_fit"] and not p["reserved_labels_received"]
    r=score(old,s,k,p,proposal_sha256=checksum(p))
    assert r["status"]=="revision_supported_on_supplied_data"
    assert r["candidate"]=={"mse":"0","within_tolerance":8}
    assert all(r["checks"].values()) and not r["automatic_promotion"]
    assert not r["independently_validated"] and not r["neural_training_performed"]

def test_no_supported_revision():
    old,s,k=fixture();s["degree"]=1
    p=propose(old,s)
    assert p["status"]=="no_supported_revision"
    assert p["candidate_model"]==p["incumbent_model"]
    r=score(old,s,k,p,proposal_sha256=checksum(p))
    assert r["status"]=="revision_not_qualified"

def test_prior_test_labels_not_used():
    old,s,k=fixture()
    changed=deepcopy(old["request"])
    changed["observations"]["test"][0]["y"]="999"
    new_old=discover(changed)
    a=propose(old,s);b=propose(new_old,s)
    for field in ("candidate_model","candidate_development_mse","predictions","search"):
        assert a[field]==b[field]

def test_fresh_test_failure_without_refit():
    old,s,k=fixture();a=propose(old,s)
    for item in k["answers"]:item["y"]="999"
    s["key_sha256"]=checksum(k);b=propose(old,s)
    assert a["predictions"]==b["predictions"] and a["candidate_model"]==b["candidate_model"]
    r=score(old,s,k,b,proposal_sha256=checksum(b))
    assert r["status"]=="revision_not_qualified" and r["candidate"]["within_tolerance"]==0

def test_commitments_and_forged_proposal():
    old,s,k=fixture();p=propose(old,s);frozen=checksum(p)
    changed=deepcopy(p);changed["predictions"][0]["candidate"]="1000"
    with pytest.raises(ValueError,match="frozen commitment"):score(old,s,k,changed,proposal_sha256=frozen)
    with pytest.raises(ValueError,match="implementation mismatch"):score(old,s,k,changed,proposal_sha256=checksum(changed))
    k["answers"][0]["y"]="0"
    with pytest.raises(ValueError,match="Key differs"):score(old,s,k,p,proposal_sha256=frozen)

@pytest.mark.parametrize("part",["train","validation","questions"])
def test_old_points_cannot_reappear(part):
    old,s,k=fixture()
    rows=s["questions"] if part=="questions" else s["development"][part]
    rows[0]["x"]=["2"]
    with pytest.raises(ValueError,match="overlaps"):propose(old,s)

def test_old_report_must_reproduce():
    old,s,k=fixture();old["status"]="candidate_supported_on_supplied_data"
    old["sha256"]=checksum({k:v for k,v in old.items() if k!="sha256"})
    with pytest.raises(ValueError,match="does not reproduce"):propose(old,s)

def test_no_revision_without_observed_failure():
    old,s,k=fixture();request=deepcopy(old["request"]);request["degree"]=2
    good=discover(request)
    with pytest.raises(ValueError,match="observed failure"):propose(good,s)

def test_reject_label_leak():
    old,s,k=fixture();s["questions"][0]["y"]="0"
    with pytest.raises(ValueError):propose(old,s)
