import pytest
from super_professeur.sapiens_execution import VERSION,plan
from super_professeur.sapiens_multitask_gpu import configuration
from super_professeur.science import digest

def artifacts():
    cfg=configuration("lora",1,4)
    a={"version":VERSION,"configuration":cfg,"corpus":{"corpus_sha256":"source","all_targets_passed":True},
       "token_audit":{"train_encoding_sha256":"encoded"},"versions":{"transformers":"4.50.0"},
       "real_tokenizer_audit_passed":True}
    a["report_sha256"]=digest(a)
    s={"version":"gpu-smoke-v1","configuration":cfg,"gpu_smoke_test_passed":True,"checkpoint_reload_verified":True,
       "adapter_changed":True,"optimizer_steps":1,"examples":4,"source_corpus_sha256":"source",
       "token_audit":a["token_audit"],"environment":{"transformers":"4.50.0"},"step_seconds":2}
    return a,s,cfg

def call(a,s,c,cap="10"):
    return plan(a,s,c,hourly_rate="1",maximum_cost=cap,evaluation_seconds_per_case="2")

def test_plan():
    a,s,c=artifacts()
    r=call(a,s,c)
    assert r["pilot_plan_within_estimated_compute_budget"]
    assert not r["training_started"]
    assert not r["provider_budget_enforced"]
    assert not call(a,s,c,"0.01")["pilot_plan_within_estimated_compute_budget"]

def test_reject():
    a,s,c=artifacts()
    s["source_corpus_sha256"]="other"
    with pytest.raises(ValueError):call(a,s,c)
    a,s,c=artifacts()
    a["versions"]["transformers"]="other"
    with pytest.raises(ValueError):call(a,s,c)
    a,s,c=artifacts()
    with pytest.raises(ValueError):call(a,s,configuration("qlora",1,4))
