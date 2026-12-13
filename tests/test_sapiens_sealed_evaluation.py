from copy import deepcopy
import json
import pytest
from super_professeur.sapiens_sealed_evaluation import DOMAINS,ROLES,freeze,score,checksum

def fixture():
    questions=[];answers=[];outputs={r:{"configuration_sha256":str(i+1)*64,"runner_sha256":"a"*64,"records":[]} for i,r in enumerate(ROLES)}
    for d in DOMAINS:
        for lang in ("fr","en"):
            for i in range(6):
                ident=f"{d}-{lang}-{i}"
                questions.append({"id":ident,"domain":d,"language":lang,"prompt":f"Synthetic diagnostic {ident}"})
                good={"steps":["observe","test"]} if d=="method_order" else {"tool":"abstain","arguments":{"missing":["mass"]},"result":{"status":"insufficient_information"}}
                bad={"steps":["test","observe"]} if d=="method_order" else {"tool":"abstain","arguments":{"missing":["mass"]},"result":{"status":"wrong"}}
                answers.append({"id":ident,"acceptable":[good]})
                for role in ROLES:
                    right=role=="candidate" or i<(3 if role=="base" else 4)
                    outputs[role]["records"].append({"id":ident,"status":"completed","output":json.dumps(good if right else bad)})
    key={"suite":"synthetic","nonce":"f"*64,"answers":answers}
    sheet={"suite":"synthetic","declared_author":"fixture author","declared_custodian":"fixture custodian","key_sha256":checksum(key),"questions":questions}
    return sheet,key,outputs

def test_full_gate_not_independent_validation():
    s,k,o=fixture();b=freeze(s,o);r=score(s,k,b,predictions_sha256=checksum(b))
    assert r["cases"]==60
    assert [r["totals"][role]["correct"] for role in ROLES]==[30,60,40]
    assert r["proposed_structured_task_gate_passed"]
    assert all(r["checks"].values())
    assert not r["independent_validation"] and not r["technical_pilot_ready"]
    assert not r["inference_provenance_verified"] and not r["pedagogical_quality_verified"]
    assert not r["automatic_promotion"]

def test_regression_despite_high_total():
    s,k,o=fixture()
    o["candidate"]["records"][0]["output"]=json.dumps({"tool":"abstain","arguments":{},"result":{}})
    b=freeze(s,o);r=score(s,k,b,predictions_sha256=checksum(b))
    assert r["totals"]["candidate"]["correct"]==59
    assert r["lost_successes"]=={"base":1,"deterministic":1}
    assert not r["proposed_structured_task_gate_passed"]

def test_unavailable_and_malformed_never_count_as_abstention():
    s,k,o=fixture()
    o["candidate"]["records"][0].update(status="unavailable",output="")
    o["candidate"]["records"][1]["output"]='{"tool":"abstain","tool":"abstain","arguments":{},"result":{}}'
    b=freeze(s,o);r=score(s,k,b,predictions_sha256=checksum(b))
    assert r["totals"]["candidate"]["available"]==59
    assert r["totals"]["candidate"]["format_valid"]==58
    assert not r["checks"]["all_inference_completed"]
    assert not r["checks"]["candidate_all_outputs_valid"]

def test_frozen_key_and_bundle():
    s,k,o=fixture();b=freeze(s,o);h=checksum(b)
    changed=deepcopy(b);changed["outputs"]["candidate"]["records"][0]["output"]="{}"
    with pytest.raises(ValueError,match="frozen commitment"):score(s,k,changed,predictions_sha256=h)
    changed=deepcopy(b);changed["scorer_sha256"]="0"*64
    with pytest.raises(ValueError,match="scorer mismatch"):score(s,k,changed,predictions_sha256=checksum(changed))
    k["nonce"]="0"*64
    with pytest.raises(ValueError,match="key commitment"):score(s,k,b,predictions_sha256=h)

def test_order_invariant_freeze():
    s,k,o=fixture();b=freeze(s,o)
    for role in ROLES:o[role]["records"].reverse()
    assert freeze(s,o)==b

@pytest.mark.parametrize("case",["duplicate_prompt","missing_stratum","same_custodian","duplicate_id","wrong_runner","same_configuration","missing_prediction","label_in_question"])
def test_invalid_input(case):
    s,k,o=fixture()
    if case=="duplicate_prompt":s["questions"][1]["prompt"]=s["questions"][0]["prompt"]
    elif case=="missing_stratum":s["questions"][0]["language"]="en"
    elif case=="same_custodian":s["declared_custodian"]=s["declared_author"].upper()
    elif case=="duplicate_id":o["base"]["records"][1]["id"]=o["base"]["records"][0]["id"]
    elif case=="wrong_runner":o["candidate"]["runner_sha256"]="0"*64
    elif case=="same_configuration":o["candidate"]["configuration_sha256"]=o["base"]["configuration_sha256"]
    elif case=="missing_prediction":o["candidate"]["records"].pop()
    else:s["questions"][0]["answer"]={}
    with pytest.raises(ValueError):freeze(s,o)

def test_invalid_committed_answer():
    s,k,o=fixture();k["answers"][0]["acceptable"]=[{"tool":"shell","arguments":{},"result":{}}]
    s["key_sha256"]=checksum(k);b=freeze(s,o)
    with pytest.raises(ValueError,match="structured target"):score(s,k,b,predictions_sha256=checksum(b))
