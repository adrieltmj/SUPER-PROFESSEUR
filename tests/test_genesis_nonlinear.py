import math
from copy import deepcopy
import pytest
from super_professeur.genesis_nonlinear import simulate,reproduce

def poly(*terms):
    return [{"powers":list(p),"coefficient":str(c)} for p,c in terms]

def oscillator():
    return {"initial":["1","0"],"field":[poly(((0,1),1)),poly(((1,0),-1))],
            "duration":"1","steps":32,"agreement_tolerance":"1/1000",
            "invariants":[poly(((2,0),1),((0,2),1))],"invariant_tolerance":"1/100000"}

def test_oscillator_and_symbolic_conservation():
    r=simulate(oscillator())
    assert r["status"]=="numerical_agreement_on_sampled_grid"
    assert r["invariants"][0]["exact_lie_derivative_zero"]
    assert r["invariants"][0]["sampled_max_absolute_drift"]<1e-5
    x,v=r["trajectory"][-1]["state"]
    assert abs(x-math.cos(1))<1e-8 and abs(v+math.sin(1))<1e-8
    assert r["diagnostics"]["refinement_difference_nonincreasing"]
    assert not r["rigorous_numerical_error_bound"] and not r["physical_validation"]
    assert reproduce(r)["matches"]

def test_nonlinear_logistic_reference():
    d={"initial":["1/2"],"field":[poly(((1,),1),((2,),-1))],
       "duration":"2","steps":32,"agreement_tolerance":"1/1000","invariants":[],"invariant_tolerance":"0"}
    r=simulate(d)
    assert r["status"]=="numerical_agreement_on_sampled_grid"
    assert abs(r["trajectory"][-1]["state"][0]-1/(1+math.exp(-2)))<1e-8

def test_constant_four_state_field():
    d={"initial":["0"]*4,"field":[poly(((0,0,0,0),i)) for i in range(1,5)],
       "duration":"1","steps":4,"agreement_tolerance":"0","invariants":[],"invariant_tolerance":"0"}
    r=simulate(d)
    assert r["status"]=="numerical_agreement_on_sampled_grid"
    assert r["trajectory"][-1]["state"]==[1.,2.,3.,4.]
    assert len(r["trajectory"])==5

def test_disagreement_and_false_invariant():
    d=oscillator();d["steps"]=4;d["agreement_tolerance"]="0"
    d["invariants"]=[poly(((1,0),1))]
    r=simulate(d)
    assert r["status"]=="simulation_requires_review"
    assert "numerical_disagreement" in r["blockers"]
    assert "proposed_invariant_not_symbolically_conserved" in r["blockers"]
    assert "invariant_drift_exceeds_tolerance" in r["blockers"]

def test_runaway_stops_without_success():
    d={"initial":["10"],"field":[poly(((3,),1))],"duration":"1","steps":4,
       "agreement_tolerance":"1","invariants":[],"invariant_tolerance":"1"}
    r=simulate(d)
    assert r["status"]=="simulation_unresolved"
    assert r["trajectory"]==[] and r["diagnostics"] is None

@pytest.mark.parametrize("case",["dimension","degree","duration","steps","tolerance","invariants","bad_number","missing"])
def test_invalid_input(case):
    d=oscillator()
    if case=="dimension":d["field"].pop()
    elif case=="degree":d["field"][0]=poly(((4,0),1))
    elif case=="duration":d["duration"]="21"
    elif case=="steps":d["steps"]=True
    elif case=="tolerance":d["agreement_tolerance"]="-1"
    elif case=="invariants":d["invariants"]*=3
    elif case=="bad_number":d["initial"][0]="1/0"
    else:del d["duration"]
    with pytest.raises(ValueError):simulate(d)

def test_checksum():
    r=simulate(oscillator());r["status"]="validated_physics"
    with pytest.raises(ValueError,match="checksum"):reproduce(r)
