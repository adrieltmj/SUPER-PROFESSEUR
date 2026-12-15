import pytest
from super_professeur.sapiens_absolute_sft import curriculum,paired,budget,require_reviews
from super_professeur.sapiens_absolute_admission import corpus
from super_professeur.sapiens_staged_training import experiment_config,run

def test_absolute_plan():
    _,stages,h,p=curriculum()
    assert len(stages[0][1])==8512
    assert p["evaluation_counts"]=={"validation":1496,"transfer":1496}
    assert not set(p["training_ids"])&set(p["evaluation_ids"])
    b=budget("1","100","1","1")
    assert b["optimizer_updates"]==4256 and b["generation_cases"]==5996
    cfg=experiment_config("absolute","cuda")
    assert cfg["stage_repeats"]==2 and cfg["epochs"]==1
    with pytest.raises(ValueError):experiment_config("absolute","cpu")

def test_paired_and_admission(tmp_path):
    _,_,h,_=curriculum()
    good={s:{r["id"]:r["completion"] for r in rows} for s,rows in h.items()}
    bad={s:{r["id"]:"" for r in rows} for s,rows in h.items()}
    assert paired(h,bad,good)["internal_gate_passed"]
    assert not paired(h,good,bad)["internal_gate_passed"]
    _,m=corpus()
    with pytest.raises(ValueError):require_reviews(m,{})
    with pytest.raises(ValueError):run(tmp_path/"blocked","cuda",allow_compute=True,preset="absolute",max_minutes=30)
    assert not (tmp_path/"blocked").exists()
