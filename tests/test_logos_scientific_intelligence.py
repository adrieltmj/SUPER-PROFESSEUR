from fractions import Fraction
import pytest
from super_professeur.logos_scientific_intelligence import (
    Hypothesis,evaluate,compare_polynomials,compare_observations,
    simulate_decay,knowledge_record)

def test_exact_evaluation():
    h=Hypothesis("quadratic",(1,"1/2",3))
    assert evaluate(h,2)==Fraction(14)

def test_polynomial_identity():
    a=Hypothesis("a",(1,2))
    b=Hypothesis("b",(1,2,0))
    result=compare_polynomials(a,b)
    assert result["status"]=="polynomial_identity_proven"
    assert result["counterexample"] is None

def test_counterexample():
    a=Hypothesis("linear",(0,1))
    b=Hypothesis("quadratic",(0,0,1))
    result=compare_polynomials(a,b,lower=0,upper=3)
    assert result["status"]=="polynomial_identity_disproved"
    assert result["counterexample"]=={"x":2,"left":"2","right":"4"}

def test_observations():
    h=Hypothesis("linear",(1,2))
    result=compare_observations(h,[{"x":2,"y":"51/10","tolerance":"1/10"},
                                   {"x":3,"y":9,"tolerance":0}])
    assert result["passed"]==1
    assert not result["causality_proven"]

def test_decay_convergence():
    result=simulate_decay(1,1,steps=100)
    assert result["fine_error"]<result["coarse_error"]
    assert result["convergence_observed"]
    assert not result["physical_validation"]

def test_unstable_simulation():
    with pytest.raises(ValueError):
        simulate_decay(100,1,duration=10,steps=2)

def test_knowledge_quarantine():
    h=Hypothesis("test",(1,2))
    checks=[compare_polynomials(h,h)]
    result=knowledge_record(h,checks)
    assert result==knowledge_record(h,checks)
    assert len(result["sha256"])==64
    assert not result["teaching_as_fact_authorized"]

def test_invalid_coefficient():
    with pytest.raises(ValueError):
        Hypothesis("invalid",(float("nan"),))
