import pytest
from super_professeur.sapiens_pilot_control import prepare,verify_plan,launch
from super_professeur.sapiens_error_analysis import analyze,replay
from super_professeur.sapiens_tuning import candidates,choose
from super_professeur.sapiens_unified import build
from super_professeur.sapiens_multitask_gpu import configuration
from super_professeur.sapiens_execution import VERSION
from super_professeur.science import digest

def artifacts():
    cfg=configuration("lora",1,4)
    a={"version":VERSION,"configuration":cfg,"corpus":{"corpus_sha256":"source","all_targets_passed":True},
       "token_audit":{"train_encoding_sha256":"encoded"},"versions":{"transformers":"4.50.0"},"real_tokenizer_audit_passed":True}
    a["report_sha256"]=digest(a)
    s={"version":"gpu-smoke-v1","configuration":cfg,"gpu_smoke_test_passed":True,"checkpoint_reload_verified":True,
       "adapter_changed":True,"optimizer_steps":1,"examples":4,"source_corpus_sha256":"source",
       "token_audit":a["token_audit"],"environment":{"transformers":"4.50.0"},"step_seconds":2}
    return a,s

def test_gate(tmp_path):
    a,s=artifacts()
    inputs={"hourly_rate":"1","maximum_cost":"10","evaluation_seconds_per_case":"2"}
    p=prepare(a,s,1,inputs)
    assert verify_plan(a,s,p)==configuration("lora",1,4)
    with pytest.raises(ValueError):launch(a,s,p,tmp_path/"run")
    p["projection"]["within_declared_cap"]=False
    with pytest.raises(ValueError):verify_plan(a,s,p)

def test_error_replay():
    rows,_,_=build()
    out=[{"id":r["id"],"output":r["completion"]} for r in rows["train"]]
    out[0]["output"]=""
    report=analyze("train",out)
    assert report["correct"]==2015 and report["errors"][0]["category"]=="empty"
    data,m=replay(out)
    assert len(data)==2017 and data[-1]["id"]==out[0]["id"]
    assert not m["validation_or_transfer_used_for_training"]

def test_tuning():
    trials=[r|{"validation_outputs":[r["id"]]} for r in candidates()]
    def fake(split,outputs):
        assert split=="validation"
        n=2 if outputs==["epoch-1"] else 3
        return {"correct":n,"total":4,"sources":{"a":{"correct":n,"total":4}}}
    assert choose(trials,fake)["selected"]=="epoch-2"
    with pytest.raises(ValueError):choose(trials[:2],fake)
