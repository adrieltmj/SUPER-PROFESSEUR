import pytest
from super_professeur.sapiens_grand_training import curriculum,plan
from super_professeur.sapiens_staged_training import experiment_config,run
from super_professeur.sapiens_replay_guard import retention

def test_curriculum():
    rows,stages,held,p=curriculum()
    assert p["stage_counts"]=={"multidisciplinary":4416,"pedagogy":12}
    assert p["evaluation_counts"]=={"validation":984,"transfer":984}
    assert len(set(p["training_ids"])&set(p["evaluation_ids"]))==0
    assert not p["independent_benchmark"]
    assert curriculum()[3]["plan_sha256"]==p["plan_sha256"]

def test_plan():
    r=plan("1","20","1","1")
    assert r["optimizer_updates"]==1107 and r["generation_cases"]==3946
    assert r["within_declared_cap"] and not r["training_started"]
    assert not plan("10","1","10","10")["within_declared_cap"]
    with pytest.raises(ValueError):experiment_config("grand","cpu")
    with pytest.raises(ValueError):run("unused","cuda",preset="grand")
    with pytest.raises(ValueError):run("unused","cuda",preset="grand",allow_compute=True)

def test_full_paired_gate():
    rows,_,held,_=curriculum()
    after={k:{r["id"]:r["completion"] for r in v} for k,v in held.items()}
    before={k:{r["id"]:"" for r in v} for k,v in held.items()}
    r=retention(before,after)
    assert r["internal_gate_passed"] and r["gained"]==1968 and not r["expert_quality_certified"]
    with pytest.raises(ValueError):retention(before,{"validation":{},"transfer":after["transfer"]})
