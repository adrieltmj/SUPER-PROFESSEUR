import pytest
from super_professeur.sapiens_curriculum import digest
from super_professeur.sapiens_v5_audit import evidence
from super_professeur.sapiens_v6_retention import probes,RetentionGate

A="a"*64;B="b"*64;C="c"*64;F="f"*64
def reports(adapter,old_good,new_good):
    def make(rows,n):
        return {"suite_sha256":digest(rows),"adapter_sha256":adapter,"records":[
            {"id":r["id"],"completed":True,"output":r.get("chosen",r["expected"]) if i<n else "UNSUPPORTED"}
            for i,r in enumerate(rows)]}
    return make(evidence()["development"],old_good),make(probes(),new_good)

def test_probes():
    assert len(probes())==20
    assert len({r["group"] for r in probes()})==10

def test_gains_then_protect_best():
    gate=RetentionGate(A,F)
    assert gate.observe(0,A,F,*reports(A,1,1))["selected"]
    assert gate.observe(8,B,F,*reports(B,2,2))["selected"]
    decision=gate.observe(16,C,F,*reports(C,1,3))
    assert not decision["selected"] and decision["best_lost"] and not decision["baseline_lost"]
    assert decision["restore_required"] and decision["retained_adapter_sha256"]==B
    with pytest.raises(ValueError):gate.observe(24,B,F,*reports(B,2,2))
    with pytest.raises(ValueError):gate.acknowledge_restore(A,F,True)
    with pytest.raises(ValueError):gate.acknowledge_restore(B,F,False)
    gate.acknowledge_restore(B,F,True)
    gate.finish(B,F,"authorized_budget")
    assert gate.manifest()["finalized"]

def test_frozen_base_and_identity():
    gate=RetentionGate(A,F)
    gate.observe(0,A,F,*reports(A,1,1))
    with pytest.raises(ValueError):gate.observe(8,B,C,*reports(B,2,2))
    with pytest.raises(ValueError):gate.observe(8,A,F,*reports(A,2,2))
    assert len(gate.manifest()["history"])==1
    for step in (8,16,24):
        d=gate.observe(step,A,F,*reports(A,1,1))
    assert d["halt"]
    gate.finish(A,F,"patience_or_budget")
    assert gate.manifest()["selected_step"]==0

def test_reject_baseline_regression_even_with_more_methods():
    gate=RetentionGate(A,F)
    gate.observe(0,A,F,*reports(A,3,1))
    d=gate.observe(8,B,F,*reports(B,2,20))
    assert d["baseline_lost"] and not d["selected"]
    with pytest.raises(ValueError):gate.finish(A,F,"safe_abort")
