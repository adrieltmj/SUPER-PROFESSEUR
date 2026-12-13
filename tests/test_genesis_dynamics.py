from copy import deepcopy
from fractions import Fraction
import pytest
from super_professeur.genesis_dynamics import discover,reproduce,midpoint_step,rollout

def data(fn,n=1,step=Fraction(1),initials=(1,3,5),terms=None):
    trajectories={}
    for part,start in zip(("train","validation","test"),initials):
        times=[step*i for i in range(5)]
        trajectories[part]=[{"t":str(t),"x":[str(v) for v in fn(start,t)]} for t in times]
    return {"variables":n,"max_terms":terms or n+1,"derivative_tolerance":"0",
            "trajectory_tolerance":"0","trajectories":trajectories}

def test_constant_acceleration():
    # x'=v, v'=2. Quadratic positions satisfy implicit midpoint exactly.
    request=data(lambda start,t:(start+t+t*t,1+2*t),n=2)
    r=discover(request)
    assert r["matrix"]==[["0","1"],["0","0"]]
    assert r["intercept"]==["0","2"]
    assert r["within_declared_tolerances"]
    assert all(x["mse"]=="0" for x in r["rollouts"].values())
    assert r["rollouts"]["test"]["initial_state_only"]
    assert not r["physical_validation"] and not r["eligible_for_teaching_as_fact"]
    assert reproduce(r)["matches"]

def test_exponential_midpoint_data():
    # Discrete midpoint with h=1 and rate=-2/3 multiplies state by 1/2.
    r=discover(data(lambda start,t:(Fraction(start)*Fraction(1,2)**int(t),)))
    assert r["matrix"]==[["-2/3"]] and r["intercept"]==["0"]
    assert r["rollouts"]["test"]["mse"]=="0"
    assert r["status"]=="candidate_supported_on_supplied_data"

def test_reserved_states_do_not_guide_selection_or_rollout():
    request=data(lambda start,t:(start+t+t*t,1+2*t),n=2)
    good=discover(request)
    changed=deepcopy(request)
    changed["trajectories"]["test"][1]["x"]=["999","999"]
    bad=discover(changed)
    for key in ("matrix","intercept","components"):assert good[key]==bad[key]
    assert [p["predicted"] for p in good["rollouts"]["test"]["predictions"]]==[p["predicted"] for p in bad["rollouts"]["test"]["predictions"]]
    assert bad["status"]=="candidate_not_supported"
    assert not bad["within_declared_tolerances"]

def test_singular_step_rejected_without_guessing():
    F=Fraction
    result,reason=midpoint_step([[F(2)]],[F(0)],(F(1),),F(1))
    assert result is None and reason=="singular_midpoint_step"
    result,reason=rollout([[F(2)]],[F(0)],(F(1),),[F(0),F(1,2),F(3,2)])
    assert result is None and reason=="singular_midpoint_step"

def test_zero_field():
    r=discover(data(lambda start,t:(start,)))
    assert r["matrix"]==[["0"]] and r["intercept"]==["0"]
    assert r["rollouts"]["test"]["mse"]=="0"

def test_resource_bound():
    F=Fraction
    result,reason=midpoint_step([[F(0)]],[F(0)],(F(2**256),),F(1))
    assert result is None and reason=="state_resource_bound"

@pytest.mark.parametrize("case",["same_initial","duplicate_time","too_short_step","too_long_step","bad_number","negative_tolerance","missing_part","bad_variables","bad_terms"])
def test_invalid_experiments(case):
    request=data(lambda start,t:(start+t,))
    if case=="same_initial":request["trajectories"]["test"][0]["x"]=request["trajectories"]["train"][0]["x"]
    elif case=="duplicate_time":request["trajectories"]["train"][1]["t"]="0"
    elif case=="too_short_step":request["trajectories"]["train"][1]["t"]="1/10000"
    elif case=="too_long_step":request["trajectories"]["train"][1]["t"]="11"
    elif case=="bad_number":request["trajectories"]["train"][0]["x"]=["1/0"]
    elif case=="negative_tolerance":request["trajectory_tolerance"]="-1"
    elif case=="missing_part":del request["trajectories"]["test"]
    elif case=="bad_variables":request["variables"]=True
    else:request["max_terms"]=3
    with pytest.raises(ValueError):discover(request)

def test_checksum():
    r=discover(data(lambda start,t:(start+t,)))
    r["intercept"]=["99"]
    with pytest.raises(ValueError,match="checksum"):reproduce(r)
