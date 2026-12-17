import pytest
from super_professeur.genesis_advanced_discovery import discover,reproduce,teaching_outline

def samples(xs):
    return [(x,2*x*x-3*x+1) for x in xs]

def test_exact_discovery():
    result=discover(samples(range(8)),samples(range(8,11)))
    assert result["status"]=="heldout_consistent"
    assert result["degree"]==2
    assert result["coefficients"]==["1","-3","2"]
    assert not result["novelty_proven"]

def test_rejected_prediction():
    result=discover(samples(range(8)),[(8,0),(9,0),(10,0)])
    assert result["status"]=="heldout_rejected"
    with pytest.raises(ValueError):
        teaching_outline(result)

def test_overlap():
    with pytest.raises(ValueError,match="overlap"):
        discover(samples(range(8)),samples(range(7,10)))

def test_no_fit():
    result=discover([(x,2**x) for x in range(8)],[(x,2**x) for x in range(8,11)])
    assert result["status"]=="no_exact_fit"

def test_reproduction():
    result=reproduce(["1","-3","2"],samples(range(8,11)))
    assert result["passed"]==result["total"]==3
    assert not result["independent_reviewer_verified"]

def test_teaching():
    result=teaching_outline(discover(samples(range(8)),samples(range(8,11))))
    assert not result["teaching_as_fact_authorized"]
    assert len(result["steps"])==5
