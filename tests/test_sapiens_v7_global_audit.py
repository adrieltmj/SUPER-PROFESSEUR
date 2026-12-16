from copy import deepcopy
import pytest
from super_professeur.sapiens_v7_runner import assert_matched_prefix,feasible_arm_seconds,trial
from super_professeur.sapiens_v7_exploration import POLICIES
def test_direct_trial_locked():
    with pytest.raises(PermissionError):trial(*([None]*11))
def test_matched_prefix():
    decision={"adapter_sha256":"a","base_sha256":"b","observations_sha256":"c"}
    c={"step":0,"development":{},"methods":{},"decision":decision}
    t={"steps":[{"value":i} for i in range(24)],"checkpoints":[deepcopy(c) for _ in range(4)]}
    reports={p:deepcopy(t) for p in POLICIES}
    assert assert_matched_prefix(reports)
    reports[POLICIES[1]]["steps"][8]["value"]=99
    assert assert_matched_prefix(reports)
    reports[POLICIES[1]]["steps"][0]["value"]=99
    with pytest.raises(ValueError):assert_matched_prefix(reports)
def test_budget_screen():
    prior={"evaluation_seconds":50.}
    h={"arms":{"a":{"elapsed_seconds":320.},"b":{"elapsed_seconds":350.}}}
    assert feasible_arm_seconds(1200,prior,h)==585
    with pytest.raises(ValueError):feasible_arm_seconds(700,prior,h)
