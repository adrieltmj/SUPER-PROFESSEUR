import copy
import pytest
from super_professeur.logos_expansion_gate import assess,rescore
from super_professeur.logos_expansion import curriculum_v4,BASE_SHA,V3_SHA,EPOCHS,LR,TOKEN_BUDGET
from super_professeur.logos_reasoning_pilot import curriculum,metrics
from super_professeur.logos_retention import retention
from super_professeur.sapiens_training import MODEL,REVISION

def records(rows,correct):
    return [{"id":r["id"],"raw":r["chosen"] if correct else "unknown",
             "correct":correct,"format_valid":correct} for r in rows]

def pair(rows,before,after):
    a,b=records(rows,before),records(rows,after)
    return {"before":a,"after":b,"comparison":metrics(a,b)}

def fixture():
    old,new=curriculum(),curriculum_v4()
    prior={s:{"after":records(old[s],True)} for s in ("development","transfer")}
    candidate={"model":MODEL,"revision":REVISION,
        "training":{"adapter_before_sha256":V3_SHA,"adapter_after_sha256":"a"*64,
                    "base_before_sha256":BASE_SHA,"base_after_sha256":BASE_SHA,
                    "base_unchanged":True,"weights_changed":True,"examples":96,
                    "epochs":EPOCHS,"optimizer_steps":48,"learning_rate":LR},
        "manifest":{"parent_adapter_sha256":V3_SHA,"input_tokens_all_epochs":20000,
                    "token_budget":TOKEN_BUDGET,"replay_examples":48,"new_examples":48,"held_out_used":False},
        "restored_v3_outputs_identical":True,"automatic_promotion":False,
        "old_skills":{s:pair(old[s],True,True) for s in ("development","transfer")},
        "new_skills":{s:pair(new[s],False,True) for s in ("validation","transfer")}}
    candidate["retention"]=retention(prior,candidate["old_skills"])
    return prior,candidate

def test_review_not_promotion():
    a,b=fixture()
    r=assess(a,b)
    assert r["eligible_for_manual_review"]
    assert not r["automatic_promotion"]
    assert not r["external_quality_gate_passed"]

def test_old_skill_loss_blocks_review():
    a,b=fixture()
    b["old_skills"]["transfer"]=pair(curriculum()["transfer"],True,False)
    b["retention"]=retention(a,b["old_skills"])
    r=assess(a,b)
    assert not r["eligible_for_manual_review"]
    assert not r["checks"]["no_old_answer_regression"]

def test_no_new_gain_blocks_review():
    a,b=fixture()
    b["new_skills"]["transfer"]=pair(curriculum_v4()["transfer"],False,False)
    assert not assess(a,b)["eligible_for_manual_review"]

def test_tampering_rejected():
    a,b=fixture()
    b["new_skills"]["transfer"]["after"][0]["raw"]="unknown"
    with pytest.raises(ValueError,match="rescoring"):
        assess(a,b)

def test_wrong_parent_blocks_review():
    a,b=fixture()
    b["training"]["adapter_before_sha256"]="b"*64
    assert not assess(a,b)["eligible_for_manual_review"]
