import pytest
from super_professeur.sapiens_curriculum import digest
from super_professeur.sapiens_v6_reinforced import reinforced_plan
from super_professeur.sapiens_v6_r1_approval import PLAN_SHA,REPORT_SHA,TRAINING_ENABLED,verified_preflight
from super_professeur.sapiens_v6_runner import authorize,execute
from super_professeur.sapiens_v6_experiment import compare_trials
from super_professeur.sapiens_v6_objective import scalar_objective
from super_professeur.sapiens_v6_retention import probes
from super_professeur.sapiens_v5_audit import evidence

def test_r1_pinned_and_locked(tmp_path):
    assert digest(reinforced_plan())==PLAN_SHA and TRAINING_ENABLED is False
    out=tmp_path/"never-created"
    with pytest.raises(ValueError,match="locked"):
        execute("train","TRAIN-V6-R1-ONCE",PLAN_SHA,tmp_path/"v3",tmp_path/"v5",out,protocol="reinforced")
    assert not out.exists()
    with pytest.raises(ValueError,match="Unapproved"):
        verified_preflight(tmp_path/"r",tmp_path/"v3",PLAN_SHA,"f"*64)
    with pytest.raises(ValueError):
        verified_preflight(tmp_path/"r",tmp_path/"v3",PLAN_SHA,REPORT_SHA)

def test_r1_replay_without_optimizer():
    p=reinforced_plan();h=p["initial_adapter_sha256"];base="b"*64
    def raw(rows):
        return {"suite_sha256":digest(rows),"adapter_sha256":h,"records":[{"id":r["id"],"completed":True,"output":"UNSUPPORTED"} for r in rows]}
    checks=[{"step":n,"adapter_sha256":h,"base_sha256":base,
             "development":raw(evidence()["development"]),"methods":raw(probes())} for n in (0,8,16,24)]
    def record(e,arm):
        pairs=[[x["index"],0.2] for x in e["pairs"]] if arm=="contrastive" else []
        return {"step":e["step"],"batch_sha256":digest(e["batch"]),"rate":e["rate"],
                "positive_nll":[1.0]*4,"penalties":pairs,
                "loss":scalar_objective(e["batch"],arm,[1.0]*4,pairs)["total"],
                "gradient_norm_before":2.0,"gradient_norm_after":1.0}
    trials={arm:{"arm":arm,"experiment_sha256":PLAN_SHA,"initial_adapter_sha256":h,
                 "environment_sha256":"c"*64,"tokenizer_sha256":"d"*64,"elapsed_seconds":100,
                 "steps":[record(e,arm) for e in p["entries"]],"checkpoints":checks,
                 "stop_reason":"retention_patience","final_adapter_sha256":h,"final_base_sha256":base}
            for arm in p["arms"]}
    r=compare_trials(trials,base,210,"reinforced")
    assert r["experiment_sha256"]==PLAN_SHA and r["matched_exposure"] and not r["automatic_promotion"]
    with pytest.raises(ValueError):compare_trials(trials,base,210)
    trials["contrastive"]["steps"][0]["batch_sha256"]="f"*64
    with pytest.raises(ValueError):compare_trials(trials,base,210,"reinforced")
