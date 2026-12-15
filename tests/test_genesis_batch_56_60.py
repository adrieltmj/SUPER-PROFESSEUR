import pytest
from super_professeur.genesis_hypotheses import hypotheses,experiments,relation
from super_professeur.genesis_diffusion import solve
from super_professeur.genesis_theory import challenge

def points(xs):
    return [{"x":str(x),"y":str(2*x)} for x in xs]
def test_hypotheses():
    r=hypotheses(points([1,2,3]),points([4,5]))
    assert r["preferred_candidate"]=="proportional"
    assert not r["scientific_claim_verified"]
    r=hypotheses(points([0,1,2]),points([3,4]))
    assert r["excluded"]==[{"family":"inverse","reason":"zero_in_domain"}]
def test_experiment():
    r=experiments(points([1,2,3]),points([4,5]),["3/2","5/2"],tolerance="10")
    assert r["measurement_executed"] is False
    with pytest.raises(ValueError):experiments(points([1,2,3]),points([4,5]),["2"])
def test_relation():
    r=relation(["1","4","9","16"],["25","36"])
    assert any(c["family"]=="quadratic_difference" and c["heldout_matches"] for c in r["candidates"])
    assert not r["unique_general_law_proved"]
def test_diffusion():
    r=solve("1/100","1","1",32,256)
    assert r["stability_condition_satisfied"] and r["coarse"]["discrete_l2_nonincreasing"]
    assert r["refinement_error_decreased"]
    with pytest.raises(ValueError):solve("1","1","1",32,8)
def test_challenge():
    r=challenge(points([1,2,3]),points([4,5]),points([6,7]))
    assert r["status"]=="not_refuted_by_supplied_test"
    assert not r["scientific_theory_validated"]
    with pytest.raises(ValueError):challenge(points([1,2,3]),points([4,5]),points([5,6]))
    r=challenge(points([1,2,3]),points([4,5]),[{"x":"6","y":"13"},{"x":"7","y":"14"}])
    assert r["status"]=="fails_declared_tolerance"
