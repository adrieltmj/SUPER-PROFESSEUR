import pytest
from super_professeur.sapiens_supremacy import combined,roadmap,preparation
from super_professeur.sapiens_multitask_gpu import configuration
from super_professeur.sapiens_preflight import estimate

def test_combined():
    rows,r=combined()
    assert r["counts"]=={"train":4416,"validation":984,"transfer":984}
    assert r["canonical_targets_accepted"]==6384
    assert len({x["id"] for v in rows.values() for x in v})==6384
    assert not r["combined_corpus_training_integrated"]
    assert not r["independent_semantic_review"]

def test_pilot():
    cfg=configuration("lora",1,4)
    assert estimate(cfg)["max_optimizer_steps"]==504
    assert estimate(configuration("lora",3,4))["max_optimizer_steps"]==1512
    r=roadmap()
    assert r["pilot_configuration"]==cfg
    assert not r["gpu_smoke_verified"] and not r["expert_quality_verified"]

def test_gate():
    with pytest.raises(ValueError):
        preparation({}, {},1,hourly_rate="1",maximum_cost="5",evaluation_seconds_per_case="1")
