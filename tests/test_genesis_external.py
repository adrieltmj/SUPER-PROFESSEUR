from copy import deepcopy
import pytest
from super_professeur.genesis_external import predict,score,checksum

def example(fn=lambda x:2*x*x+3,*,tolerance="0"):
    def row(x):return {"x":[str(x)],"y":str(fn(x))}
    questions=[{"id":f"q{i}","x":[str(i)]} for i in range(3,11)]
    key={"suite":"synthetic","answers":[{"id":q["id"],"y":str(fn(int(q["x"][0])))} for q in questions]}
    sheet={"suite":"synthetic","declared_author":"internal synthetic fixture","key_sha256":checksum(key),
           "variables":1,"degree":2,"max_terms":2,"tolerance":tolerance,
           "development":{"train":[row(x) for x in range(-5,0)],"validation":[row(x) for x in (0,1,2)]},
           "questions":questions}
    return sheet,key

def test_exact_reserved_evaluation():
    s,k=example();p=predict(s)
    assert p["model"]==[{"powers":[0],"coefficient":"3"},{"powers":[2],"coefficient":"2"}]
    assert all(set(r)=={"id","candidate","baseline"} for r in p["predictions"])
    r=score(s,k,p,predictions_sha256=checksum(p))
    assert r["candidate"]=={"mse":"0","within_tolerance":8}
    assert r["proposed_task_gate_passed"]
    assert not r["external_authorship_verified"] and not r["independent_validation"]
    assert not r["neural_training_ready"] and not r["automatic_promotion"]

def test_frozen_predictions_and_key():
    s,k=example();p=predict(s);frozen=checksum(p)
    changed=deepcopy(p);changed["predictions"][0]["candidate"]="999"
    with pytest.raises(ValueError,match="frozen commitment"):score(s,k,changed,predictions_sha256=frozen)
    # Rehashing forged predictions is not enough to pass the replay check.
    with pytest.raises(ValueError,match="implementation mismatch"):score(s,k,changed,predictions_sha256=checksum(changed))
    changed_key=deepcopy(k);changed_key["answers"][0]["y"]="999"
    with pytest.raises(ValueError,match="Answer key differs"):score(s,changed_key,p,predictions_sha256=frozen)

def test_failed_reserved_data_not_used_to_refit():
    s,k=example();original=predict(s)
    for row in k["answers"]:row["y"]="999"
    s["key_sha256"]=checksum(k);p=predict(s)
    assert p["model"]==original["model"] and p["predictions"]==original["predictions"]
    r=score(s,k,p,predictions_sha256=checksum(p))
    assert not r["proposed_task_gate_passed"]
    assert r["candidate"]["within_tolerance"]==0

def test_constant_baseline_cannot_qualify_without_gain():
    s,k=example(lambda x:3);p=predict(s)
    r=score(s,k,p,predictions_sha256=checksum(p))
    assert r["candidate"]["mse"]=="0"
    assert not r["checks"]["strict_mse_gain_over_constant"]
    assert not r["proposed_task_gate_passed"]

@pytest.mark.parametrize("case",["label","duplicate_id","duplicate_point","overlap","short","bad_hash","bad_author","bad_dimension","extra_split"])
def test_invalid_sheet(case):
    s,k=example()
    if case=="label":s["questions"][0]["y"]="3"
    elif case=="duplicate_id":s["questions"][1]["id"]=s["questions"][0]["id"]
    elif case=="duplicate_point":s["questions"][1]["x"]=s["questions"][0]["x"]
    elif case=="overlap":s["questions"][0]["x"]=["-5"]
    elif case=="short":s["questions"].pop()
    elif case=="bad_hash":s["key_sha256"]="bad"
    elif case=="bad_author":s["declared_author"]=""
    elif case=="bad_dimension":s["questions"][0]["x"]=["3","4"]
    else:s["development"]["test"]=[]
    with pytest.raises(ValueError):predict(s)

def test_recommitted_invalid_answer_ids():
    s,k=example();k["answers"][0]["id"]="unknown";s["key_sha256"]=checksum(k)
    p=predict(s)
    with pytest.raises(ValueError,match="Answer IDs mismatch"):score(s,k,p,predictions_sha256=checksum(p))

def test_wrong_implementation_hash():
    s,k=example();p=predict(s);p["implementation_sha256"]="0"*64
    with pytest.raises(ValueError,match="implementation mismatch"):score(s,k,p,predictions_sha256=checksum(p))
