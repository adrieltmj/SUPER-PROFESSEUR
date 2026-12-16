import pytest
from super_professeur.sapiens_curriculum import digest
from super_professeur.sapiens_v7_progression import curriculum,audit_plan,Progression,TRAINING_ENABLED
from super_professeur.sapiens_v7_exploration import plan
from super_professeur.sapiens_v6_r1_approval import PLAN_SHA
A="a"*64
B="b"*64

def feedback(stage,adapter=A,fail=False):
    return {"suite_sha256":stage["feedback_sha256"],"completed_batches_sha256":digest(stage["batches"]),
            "adapter_sha256":adapter,"records":[{"id":r["id"],"completed":True,"output":"INVALID" if fail else r["chosen"]} for r in stage["feedback"]]}

def test_group_disjoint_and_budget():
    p=curriculum();r=audit_plan()
    assert r["training_examples"]==168 and r["feedback_examples"]==56
    assert r["training_groups"]==42 and r["feedback_groups"]==14
    assert [s["updates"] for s in r["stages"]]==[12,60,12]
    assert [s["feedback"] for s in r["stages"]]==[8,40,8]
    assert not {x["group"] for x in p["train"]}&{x["group"] for x in p["feedback"]}
    assert all(x["split"]=="curriculum_feedback" for x in p["feedback"])
    ids={x["id"] for x in p["feedback"]}
    assert not ids&{x["id"] for s in p["stages"] for b in s["batches"] for x in b["examples"]}
    assert TRAINING_ENABLED is False and plan()["parent_plan_sha256"]==PLAN_SHA

def test_pass_each_level_without_claiming_mastery():
    g=Progression()
    for level in range(3):
        s=g.next_stage();assert s["level"]==level
        with pytest.raises(ValueError):g.next_stage()
        assert g.observe(feedback(s),A)["passed"]
    m=g.manifest()
    assert m["levels_passed"]==3 and m["stop_reason"]=="curriculum_complete"
    assert not m["independent_mastery_verified"] and not m["release_ready"]
    with pytest.raises(ValueError):g.next_stage()

def test_stop_on_failure_or_rollback():
    for adapter,fail,reason in ((A,True,"insufficient_feedback"),(B,False,"rollback")):
        g=Progression();s=g.next_stage()
        assert not g.observe(feedback(s,fail=fail),adapter)["passed"]
        assert g.manifest()["stop_reason"]==reason
        with pytest.raises(ValueError):g.next_stage()

def test_reject_invalid_report_and_order():
    g=Progression();s=g.next_stage();r=feedback(s)
    with pytest.raises(ValueError):g.observe({**r,"completed_batches_sha256":B},A)
    with pytest.raises(ValueError):g.observe({**r,"records":r["records"][::-1]},A)
    with pytest.raises(ValueError):g.observe({**r,"records":r["records"][:-1]},A)
    assert g.observe(r,A)["passed"]

def test_family_and_language_threshold():
    g=Progression();s=g.next_stage();r=feedback(s)
    r["records"][0]["output"]="INVALID"
    assert g.observe(r,A)["passed"]
    g=Progression();s=g.next_stage();r=feedback(s)
    r["records"][0]["output"]="INVALID";r["records"][1]["output"]="INVALID"
    assert not g.observe(r,A)["passed"]
