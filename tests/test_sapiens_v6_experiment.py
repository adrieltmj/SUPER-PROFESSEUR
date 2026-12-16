import pytest
from super_professeur.sapiens_curriculum import digest
from super_professeur.sapiens_v6_experiment import experiment,preflight,audit_step,compare_trials
from super_professeur.sapiens_v6_objective import scalar_objective
from super_professeur.sapiens_v6_retention import probes
from super_professeur.sapiens_v5_audit import evidence

class TinyTokenizer:
    eos_token_id=0
    def apply_chat_template(self,*args,**kwargs):return [1,2,3]
    def encode(self,*args,**kwargs):return [4,5]

def test_matched_plan_and_preflight():
    p=experiment()
    assert p["steps_per_arm"]==24 and p["total_max_steps"]==48
    assert len({(r["source"],r["id"]) for e in p["entries"] for r in e["batch"]})==96
    assert p["execution_authorized"] is False
    pre=preflight(TinyTokenizer())
    assert pre["positives"]==96 and pre["negatives"]>0 and pre["evaluation_checks"]==76
    class TooLong(TinyTokenizer):
        def encode(self,*args,**kwargs):return [1]*513
    with pytest.raises(ValueError):preflight(TooLong())

def step_record(e,arm):
    pairs=[[p["index"],0.2] for p in e["pairs"]] if arm=="contrastive" else []
    loss=scalar_objective(e["batch"],arm,[1.0]*4,pairs)["total"]
    return {"step":e["step"],"batch_sha256":digest(e["batch"]),"rate":e["rate"],"positive_nll":[1.0]*4,
            "penalties":pairs,"loss":loss,"gradient_norm_before":2.0,"gradient_norm_after":1.0}

def test_objective_and_gradient_guard():
    e=next(x for x in experiment()["entries"] if x["pairs"])
    r=step_record(e,"contrastive")
    assert audit_step("contrastive",e,r)["pair_count"]>0
    with pytest.raises(ValueError):audit_step("contrastive",e,{**r,"loss":0})
    with pytest.raises(ValueError):audit_step("contrastive",e,{**r,"gradient_norm_after":2})
    with pytest.raises(ValueError):audit_step("supervised",e,r)

def test_replay_matched_synthetic_trials():
    p=experiment();h=p["initial_adapter_sha256"];base="b"*64
    def raw(rows):
        return {"suite_sha256":digest(rows),"adapter_sha256":h,"records":[{"id":r["id"],"completed":True,"output":"UNSUPPORTED"} for r in rows]}
    checkpoints=[{"step":s,"adapter_sha256":h,"base_sha256":base,
                 "development":raw(evidence()["development"]),"methods":raw(probes())} for s in (0,8,16,24)]
    trials={arm:{"arm":arm,"experiment_sha256":digest(p),"initial_adapter_sha256":h,
                 "environment_sha256":"c"*64,"tokenizer_sha256":"d"*64,"elapsed_seconds":100,
                 "steps":[step_record(e,arm) for e in p["entries"]],"checkpoints":checkpoints,
                 "stop_reason":"retention_patience","final_adapter_sha256":h,"final_base_sha256":base} for arm in p["arms"]}
    r=compare_trials(trials,base,210)
    assert r["matched_exposure"] and not r["automatic_promotion"]
    assert r["arms"]["supervised"]["retention"]["selected_step"]==0
    with pytest.raises(ValueError):compare_trials(trials,base,1801)
    trials["contrastive"]["tokenizer_sha256"]="e"*64
    with pytest.raises(ValueError):compare_trials(trials,base,210)
