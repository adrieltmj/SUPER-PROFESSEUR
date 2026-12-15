import pytest
from super_professeur.sapiens_v3_preflight import audit,checked_stage,lineage
from super_professeur.sapiens_checkpoint_selection import partition,grade,Selection
from super_professeur.sapiens_curriculum_v3 import generate
from super_professeur.sapiens_difficulty import schedule
from super_professeur.sapiens_multidisciplinary_training import mixed_corpus

def test_audit():
    r=audit()
    assert r["max_optimizer_steps"]==188
    assert r["paired_evaluation_generations"]==1044
    assert r["exact_prompt_overlap"]==0
    assert not r["runtime_verified"]

def stage(start,end,n):
    return {"adapter_before_sha256":start,"adapter_after_sha256":end,"base_before_sha256":"a"*64,"base_after_sha256":"a"*64,
            "weights_changed":True,"base_unchanged":True,"optimizer_steps":n,"examples":n*4,"losses":[1.0]*n}

def test_broken_base():
    r=stage("b"*64,"c"*64,44)
    r["base_after_sha256"]="d"*64
    with pytest.raises(ValueError):checked_stage(r,"b"*64,"a"*64,(44,))

def test_nonfinite():
    r=stage("b"*64,"c"*64,44)
    r["losses"][0]=float("nan")
    with pytest.raises(ValueError):checked_stage(r,"b"*64,"a"*64,(44,))

def test_lineage():
    initial=stage("0"*64,"b"*64,96)
    ar=stage("b"*64,"c"*64,96)
    ar.update(method_weight=.25,ranking_losses=[1.0]*96,curriculum_schedule=schedule(generate()["train"])[1])
    dev=partition()["development"]
    report={"total":48,"records":[{"id":r["id"],"completed":True,"output":r["chosen"]} for r in dev]}
    g=grade(dev,report)
    s=Selection()
    for step,h in ((48,"c"*64),(96,"e"*64)):
        s.observe(step,g)
        s.history[-1].update(adapter_sha256=h,observations=report)
    ar["checkpoint_selection"]=s.manifest(dev,96,True)
    mix=stage("c"*64,"d"*64,44)
    mix.update(mixed_curriculum=mixed_corpus()[1],method_weight=0,ranking_losses=[])
    assert lineage(initial,ar,mix)=={"baseline_v2":"b"*64,"v3_arithmetic":"c"*64,"v3_final":"d"*64}
    ar["checkpoint_selection"]["selected_step"]=96
    with pytest.raises(ValueError):lineage(initial,ar,mix)
