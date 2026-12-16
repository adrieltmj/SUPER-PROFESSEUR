import os
from pathlib import Path
import pytest
from super_professeur.sapiens_curriculum import digest
from super_professeur.sapiens_v7_exploration import ExplorationGate,plan,TRAINING_ENABLED
from super_professeur.sapiens_v7_audit import analyze_archive
from super_professeur.sapiens_v6_r1_approval import PLAN_SHA
A="a"*64;B="b"*64;C="c"*64;D="d"*64;F="f"*64

def observations(g,adapter,correct=False,lose=False):
    def report(rows,commit,method=False):
        records=[]
        for i,r in enumerate(rows):
            out=r.get("chosen",r.get("expected")) if correct or i==0 and not lose else "INVALID"
            records.append({"id":r["id"],"output":out,"completed":True})
        return {"adapter_sha256":adapter,"suite_sha256":commit,"records":records}
    return report(g.dev,g.commitments[0]),report(g.methods,g.commitments[1],True)

def observe(g,step,adapter,**kw):
    return g.observe(step,adapter,F,*observations(g,adapter,**kw))

def test_plan_is_locked_and_single_variable():
    p=plan()
    assert TRAINING_ENABLED is False and p["execution_authorized"] is False
    assert p["parent_plan_sha256"]==PLAN_SHA and p["objective"]=="supervised"
    assert len(p["entries"])==24 and p["max_total_updates"]==48

@pytest.mark.parametrize("policy,expected_restore",[("reset_on_plateau",True),("accumulate_on_plateau",False)])
def test_plateau_control(policy,expected_restore):
    g=ExplorationGate(policy,A,F);observe(g,0,A)
    e=observe(g,8,B)
    assert e["plateau"] and e["restore_required"] is expected_restore and not e["selected"]
    if expected_restore:g.acknowledge_restore(A,F,True)
    e=observe(g,16,C)
    if e["restore_required"]:g.acknowledge_restore(A,F,True)
    e=observe(g,24,D)
    assert e["restore_required"]
    with pytest.raises(ValueError):g.finish(D,F)
    g.acknowledge_restore(A,F,True)
    assert g.finish(A,F)["release_ready"] is False

def test_regression_never_accepted():
    g=ExplorationGate("accumulate_on_plateau",A,F);observe(g,0,A)
    e=observe(g,8,B,lose=True)
    assert e["baseline_lost"] and e["restore_required"] and not e["selected"]
    with pytest.raises(ValueError):observe(g,16,C)
    with pytest.raises(ValueError):g.acknowledge_restore(B,F,True)
    g.acknowledge_restore(A,F,True)

def test_gain_can_be_selected_but_not_promoted():
    g=ExplorationGate("accumulate_on_plateau",A,F);observe(g,0,A)
    e=observe(g,8,B,correct=True)
    assert e["selected"] and e["gained"] and not e["restore_required"]
    assert not e["release_ready"]
    e=observe(g,16,C)
    assert e["best_lost"] and e["restore_required"]
    g.acknowledge_restore(B,F,True)
    e=observe(g,24,D,correct=True)
    assert not e["selected"] and e["restore_required"]
    g.acknowledge_restore(B,F,True)
    assert g.finish(B,F)["selected"]["step"]==8

def test_frozen_base_and_incomplete_rejected():
    g=ExplorationGate("accumulate_on_plateau",A,F);observe(g,0,A)
    with pytest.raises(ValueError):g.observe(8,B,C,*observations(g,B))
    with pytest.raises(ValueError):g.finish(A,F)

def test_real_r2_archive():
    root=os.environ.get("V7_REAL_ARCHIVES")
    if not root:pytest.skip("Dedicated archive-only CI")
    root=Path(root);r=analyze_archive(root/"r2.zip",root/"v3.zip",root/"r1.zip")
    assert r["verified_snapshots"]==5 and r["tensors_per_snapshot"]==120
    assert r["total_optimizer_steps"]==48 and r["identical_outputs_between_arms"]
    for a in r["arms"].values():
        assert a["selected_step"]==0
        assert [sum(b["changed_outputs"].values()) for b in a["blocks"]]==[8,8,12]
        assert all(b["clipped_steps"]==8 and b["restored"] and b["gains"]==0 and b["losses"]==0 for b in a["blocks"])
    print("V7_REAL_R2_AUDIT_OK",digest(r))
