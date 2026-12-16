import json
import struct
import hashlib
import pytest
from super_professeur.sapiens_curriculum import digest
from super_professeur.sapiens_v7_consolidation import Consolidation,verify_snapshot,TRAINING_ENABLED
from super_professeur.sapiens_v6_retention import probes
from super_professeur.sapiens_v5_audit import evidence
from super_professeur.sapiens_v6_error_audit import tensor_fingerprints
A="a"*64;B="b"*64;C="c"*64;D="d"*64;F="f"*64

def report(rows,adapter,lose=()):
    return {"suite_sha256":digest(rows),"adapter_sha256":adapter,
            "records":[{"id":r["id"],"completed":True,"output":"INVALID" if i in lose else r.get("chosen",r["expected"])} for i,r in enumerate(rows)]}

def historical(adapter,lose=()):
    return report(evidence()["development"],adapter,lose),report(probes(),adapter)

def setup():
    g=Consolidation(A,F);g.baseline(A,F,*historical(A));return g

def check(g,s,adapter,lose=(),old_loss=()):
    return g.observe(adapter,F,*historical(adapter,old_loss),report(s["cumulative_feedback"],adapter,lose),digest(s["stage"]["batches"]))

def test_cumulative_all_levels():
    g=setup()
    for adapter,count in ((B,8),(C,48),(D,56)):
        s=g.next_stage();assert len(s["cumulative_feedback"])==count
        r=check(g,s,adapter);assert r["accepted"] and not r["restore_required"]
    assert g.finish(D,F)["all_levels_passed"]
    assert not g.finish(D,F)["release_ready"] and TRAINING_ENABLED is False

def test_lost_prior_skill_blocks_next_stage():
    g=setup();s=g.next_stage();assert check(g,s,B)["accepted"]
    s=g.next_stage();r=check(g,s,C,lose=(0,))
    assert not r["accepted"] and r["protected_losses"] and r["restore_required"]
    with pytest.raises(ValueError):g.next_stage()
    with pytest.raises(ValueError):g.finish(C,F)
    with pytest.raises(ValueError):g.acknowledge_restore(C,F,True)
    g.acknowledge_restore(B,F,True)
    assert not g.finish(B,F)["all_levels_passed"]

def test_historical_regression_and_frozen_base():
    g=setup();s=g.next_stage()
    with pytest.raises(ValueError):g.observe(B,C,*historical(B),report(s["cumulative_feedback"],B),digest(s["stage"]["batches"]))
    r=check(g,s,B,old_loss=(0,))
    assert not r["accepted"] and r["restore_required"]
    g.acknowledge_restore(A,F,True)
    assert g.finish(A,F)["retained_adapter_sha256"]==A

def test_reject_incomplete_feedback():
    g=setup();s=g.next_stage();f=report(s["cumulative_feedback"],B);f["records"].pop()
    with pytest.raises(ValueError):g.observe(B,F,*historical(B),f,digest(s["stage"]["batches"]))
    assert check(g,s,B)["accepted"]

def test_snapshot_bytes(tmp_path):
    p=tmp_path/"adapter.safetensors"
    header=json.dumps({"x":{"dtype":"F32","shape":[2],"data_offsets":[0,8]}}).encode()
    data=struct.pack("<ff",1.,2.)
    p.write_bytes(struct.pack("<Q",len(header))+header+data)
    reference=tensor_fingerprints(p.read_bytes())
    expected=hashlib.sha256(b"x\0(2,)\0"+data).hexdigest()
    assert verify_snapshot(p,reference,expected)==expected
    p.write_bytes(struct.pack("<Q",len(header))+header+struct.pack("<ff",1.,3.))
    with pytest.raises(ValueError):verify_snapshot(p,reference,expected)
