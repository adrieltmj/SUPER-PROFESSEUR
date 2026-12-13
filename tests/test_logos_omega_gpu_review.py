import copy
import pytest
from super_professeur.logos_omega_gpu_review import analyze,prepare
from super_professeur.logos_omega_gpu_diagnostic import MODEL,REVISION,MAX_OUTPUT,gate
from super_professeur.logos_omega_pretrained_pilot import partitions
from super_professeur.logos_omega_foundation import digest
from super_professeur.logos_omega_stronger_base import score

def fixture():
    groups=partitions()
    rows=[{"partition":part,"id":r["id"],"raw":"", "generated_tokens":0,"hit_token_cap":False} for part,rs in groups.items() for r in rs]
    metrics={part:score(rs,[r for r in rows if r["partition"]==part]) for part,rs in groups.items()}
    report={"model":MODEL,"revision":REVISION,"protocol":"omega-gpu-384-v1","max_output_tokens":MAX_OUTPUT,"partition_sha256":digest(groups),"device":"cuda","training_performed":False,"metrics":metrics,"token_cap_hits":{p:0 for p in groups},"eligible_for_pilot_review":gate(metrics)}
    return rows,report

def test_review_does_not_authorize_training():
    rows,report=fixture()
    out=prepare(rows,report)
    assert out["review"]["partitions"]["diagnostic"]["categories"]=={"empty":12}
    assert out["review"]["requires_owner_review"]
    assert not out["ready_to_train"]
    assert not out["reserved_used_for_selection"]
    assert len(out["selection"]["rows"])==72

def test_review_rejects_tampered_or_missing_evidence():
    rows,report=fixture()
    with pytest.raises(ValueError):analyze(rows[:-1],report)
    with pytest.raises(ValueError):analyze(rows+[rows[0]],report)
    bad=copy.deepcopy(report)
    bad["metrics"]["diagnostic"]["strict_correct"]=12
    with pytest.raises(ValueError):analyze(rows,bad)
    bad=copy.deepcopy(rows)
    bad[0]["hit_token_cap"]=True
    with pytest.raises(ValueError):analyze(bad,report)
    with pytest.raises(ValueError):analyze(rows,{**report,"revision":"other"})
