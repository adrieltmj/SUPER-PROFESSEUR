import pytest
from super_professeur.sapiens_v3_evaluation import fresh,suites,commitment,identity,compare
from super_professeur.sapiens_multidisciplinary import generate as direct_suite
from super_professeur.sapiens_independent import digest,BUDGET
from super_professeur.sapiens_curriculum_v3 import generate
from collections import Counter

def test_fresh_groups():
    rows=fresh()
    assert len(rows)==48
    assert set(Counter(r["group"] for r in rows).values())=={3}
    assert Counter(r["language"] for r in rows)=={"en":24,"fr":24}
    previous={r["question"] for v in generate().values() for r in v}
    assert not previous.intersection(r["question"] for r in rows)

@pytest.fixture(scope="module")
def evidence():
    p,k=direct_suite();ss=suites();pin=commitment()
    def state(h,good):
        reports={name:{"total":len(rows),"records":[{"id":r["id"],"completed":True,"output":r["chosen"] if good else "UNSUPPORTED"} for r in rows]} for name,rows in ss.items()}
        reports["direct"]={"prompts_sha256":digest(p),"key_sha256":digest(k),"model_identity":identity(h),"budget":BUDGET,
                           "records":[{"id":r["id"],"completed":True,"output":k[r["id"]]["expected"] if good else "UNKNOWN"} for r in p]}
        return {"identity":identity(h),"suite_sha256":pin,"reports":reports}
    hashes={"baseline_v2":"a"*64,"v3_arithmetic":"b"*64,"v3_final":"c"*64}
    states={name:state(h,name!="baseline_v2") for name,h in hashes.items()}
    return states,hashes

def test_full_gate(evidence):
    states,hashes=evidence
    r=compare(states,hashes)
    assert r["pilot_thresholds_met"] and not r["release_ready"]

def test_wrong_identity(evidence):
    states,hashes=evidence
    with pytest.raises(ValueError):compare(states,{**hashes,"v3_final":"d"*64})

def test_case_regression(evidence):
    from copy import deepcopy
    states,hashes=evidence
    changed=deepcopy(states)
    changed["v3_final"]["reports"]["fresh"]["records"][0]["output"]="UNSUPPORTED"
    assert not compare(changed,hashes)["pilot_thresholds_met"]

def test_provider_failure(evidence):
    from copy import deepcopy
    states,hashes=evidence
    changed=deepcopy(states)
    changed["v3_final"]["reports"]["transfer"]["records"][0].update(completed=False,output="")
    assert not compare(changed,hashes)["pilot_thresholds_met"]
