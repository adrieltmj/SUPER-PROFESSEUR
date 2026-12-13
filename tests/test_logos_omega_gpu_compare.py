import pytest
from super_professeur.logos_omega_gpu_compare import compare
from super_professeur.logos_omega_gpu_diagnostic import MODEL,REVISION,MAX_OUTPUT,gate
from super_professeur.logos_omega_pretrained_pilot import partitions
from super_professeur.logos_omega_foundation import digest,expected,UNITS
from super_professeur.logos_omega_stronger_base import score

def evidence():
    groups=partitions()
    rows=[{"partition":p,"id":r["id"],"raw":str(expected(r["domain"],r["parameters"]))+UNITS.get(r["domain"],""),"generated_tokens":8,"hit_token_cap":False} for p,rs in groups.items() for r in rs]
    metrics={p:score(rs,[r for r in rows if r["partition"]==p]) for p,rs in groups.items()}
    report={"model":MODEL,"revision":REVISION,"protocol":"omega-gpu-384-v1","max_output_tokens":MAX_OUTPUT,"partition_sha256":digest(groups),"device":"cuda","training_performed":False,"metrics":metrics,"token_cap_hits":{p:0 for p in groups},"eligible_for_pilot_review":gate(metrics)}
    return rows,report

def test_unchanged_not_a_gain():
    rows,report=evidence()
    r=compare(rows,report,rows)
    assert r["metrics"]["strict_correct"]["overall"]["before"]==24
    assert r["metrics"]["strict_correct"]["overall"]["after"]==24
    assert not r["eligible_for_manual_review"]
    assert not r["automatic_promotion"]

def test_regression_and_missing_case():
    rows,report=evidence()
    after=[dict(r) for r in rows]
    after[0]["raw"]=""
    r=compare(rows,report,after)
    assert r["metrics"]["strict_correct"]["overall"]["lost"]==1
    assert not r["checks"]["strict_no_domain_regression"]
    with pytest.raises(ValueError):compare(rows,report,after[:-1])
    with pytest.raises(ValueError):compare(rows,report,after+[after[0]])
