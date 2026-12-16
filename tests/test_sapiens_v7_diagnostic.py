import pytest
from super_professeur.sapiens_curriculum import digest
from super_professeur.sapiens_v7_exploration import plan
from super_professeur.sapiens_v7_diagnostic import (authorize,execute,compare_observations,
    runtime_check,feasibility,PLAN_COMMITMENT,DIAGNOSTIC_ENABLED)

def test_lock_and_commitment(tmp_path):
    assert digest(plan())==PLAN_COMMITMENT and DIAGNOSTIC_ENABLED is False
    with pytest.raises(PermissionError):authorize("DIAGNOSTIC-V7",PLAN_COMMITMENT)
    out=tmp_path/"out"
    with pytest.raises(PermissionError):execute("DIAGNOSTIC-V7",PLAN_COMMITMENT,None,None,None,None,out)
    assert not out.exists()

def test_repeated_observations():
    first=[{"x":1},{"y":2}]
    prior={"baseline_observations_sha256":digest(first)}
    assert compare_observations(prior,first,first)["repeat_match"]
    assert not compare_observations(prior,first,[{},{}])["repeat_match"]
    assert not compare_observations(prior,[{},{}],[{},{}])["historical_match"]

def test_runtime_identity():
    prior={k:"x" for k in ("environment_sha256","tokenizer_sha256","base_sha256","source_hashes","tokenizer")}
    assert runtime_check(prior,prior)["matched"]
    assert runtime_check(prior,{**prior,"environment_sha256":"y"})["mismatches"]==["environment_sha256"]

def test_budget():
    historical={"arms":{"a":{"elapsed_seconds":350.},"b":{"elapsed_seconds":320.}}}
    assert feasibility(54.,historical,1200)["passed"]
    assert not feasibility(200.,historical,1200)["passed"]
    with pytest.raises(ValueError):feasibility(float("nan"),historical,1200)
