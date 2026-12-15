import pytest
from super_professeur.sapiens_qualification import budget,corpus_check,skeleton
from super_professeur.sapiens_multitask_gpu import configuration
from super_professeur.sapiens_unified import build
from super_professeur.sapiens_gpu_smoke import pick,run

def test_corpus():
    rows,original,m=build()
    r=corpus_check(rows,original,m)
    assert r["canonical_targets_checked"]==3024
    assert r["all_targets_passed"]
    assert not r["semantic_contamination_excluded"]
    assert skeleton("Calcule 2 + 3.")==skeleton("CALCULE 12 + 30.")
def test_budget():
    r=budget(configuration(batch=4),hourly_rate="1",maximum_cost="10",train_seconds_per_step="2",evaluation_seconds_per_case="1")
    assert r["optimizer_steps"]==504 and r["evaluation_cases"]==2016
    assert r["within_declared_cap"]
    assert not r["provider_budget_enforced"]
    r=budget(configuration(batch=4),hourly_rate="1",maximum_cost="0.01",train_seconds_per_step="2",evaluation_seconds_per_case="1")
    assert not r["within_declared_cap"]
    with pytest.raises(ValueError):budget(configuration(),hourly_rate="NaN",maximum_cost="10",train_seconds_per_step="2",evaluation_seconds_per_case="1")
def test_smoke_selection(tmp_path):
    rows=[{"source":s} for s in ("a","a","b","c","d")]
    assert pick(rows,list(range(5)))==[0,2,3,4]
    with pytest.raises(ValueError):run(tmp_path/"smoke")
