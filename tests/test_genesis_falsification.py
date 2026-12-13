from copy import deepcopy
from fractions import Fraction
from itertools import product
import pytest
from super_professeur.genesis_falsification import find,reproduce,enclosure,evaluate,parse_relation,MAX_BOXES

def relation(kind,*terms):
    return {"relation":kind,"terms":[{"powers":list(p),"coefficient":str(c)} for p,c in terms]}

def request(claim,domain=None,assumptions=None):
    return {"domain":domain or [["-1","1"]],"assumptions":assumptions or [],"claim":claim}

def test_verified_counterexample():
    r=find(request(relation("ge",((2,),1),((0,),-1))))
    assert r["status"]=="counterexample_verified"
    assert r["counterexample"]["point"]==["0"]
    assert r["counterexample"]["claim_value"]=="-1"
    assert r["mathematical_refutation"] and not r["conditional_mathematical_proof"]
    assert reproduce(r)["matches"]

def test_proof_square_and_cancellation():
    for claim in (relation("ge",((2,),1)),relation("eq",((1,),3),((1,),-3))):
        r=find(request(claim))
        assert r["status"]=="property_proved_on_declared_domain"
        assert r["search"]["complete_partition_certificate"]
        assert r["conditional_mathematical_proof"] and not r["physical_validation"]

def test_two_variable_enclosure_contains_grid():
    claim=relation("ge",((2,0),2),((1,1),-3),((0,1),1))
    _,poly=parse_relation(claim,2)
    box=((Fraction(-2),Fraction(1)),(Fraction(-1),Fraction(3)))
    lo,hi=enclosure(poly,box)
    for point in product(*[tuple(a+(b-a)*Fraction(i,8) for i in range(9)) for a,b in box]):
        assert lo<=evaluate(poly,point)<=hi

def test_assumptions_exclude_counterexample():
    r=find(request(relation("ge",((1,),1)),assumptions=[relation("ge",((1,),1))]))
    assert r["counterexample"] is None
    assert r["feasible_point"] is not None
    # Closed-box subdivision need not prove the implication at the boundary.
    assert r["status"] in ("inconclusive","property_proved_on_declared_domain")

def test_infeasible_assumptions_are_not_discovery():
    r=find(request(relation("ge",((0,),-1)),assumptions=[relation("ge",((0,),-1))]))
    assert r["status"]=="assumptions_infeasible_on_domain"
    assert r["feasible_point"] is None and not r["conditional_mathematical_proof"]

def test_conditional_proof_without_feasibility_witness():
    r=find(request(relation("ge",((2,),1)),domain=[["0","1"]],
                   assumptions=[relation("eq",((2,),1),((0,),"-1/2"))]))
    assert r["status"]=="conditional_property_proved_feasibility_unverified"
    assert r["conditional_mathematical_proof"] and r["feasible_point"] is None

def test_budget_inconclusive_is_not_proof():
    r=find(request(relation("ge",((1,),1),((2,),-1)),domain=[["0","1"]]))
    assert r["status"]=="inconclusive"
    assert r["search"]["unresolved_boxes"]>0
    assert r["search"]["visited_boxes"]<=MAX_BOXES
    assert not r["conditional_mathematical_proof"] and not r["mathematical_refutation"]

def test_subdivision_can_prove():
    # x^2-x+1 > 0; root enclosure is already nonnegative on [0,2]? [-1,5].
    r=find(request(relation("ge",((2,),1),((1,),-1),((0,),1)),domain=[["0","2"]]))
    assert r["status"]=="property_proved_on_declared_domain"
    assert r["search"]["visited_boxes"]>1
    assert r["search"]["complete_partition_certificate"]

def test_strict_assumption_witness_values():
    r=find(request(relation("le",((1,),1)),assumptions=[relation("ge",((1,),1),((0,),"-1/2"))]))
    assert r["status"]=="counterexample_verified"
    assert Fraction(r["counterexample"]["point"][0])>=Fraction(1,2)
    assert Fraction(r["counterexample"]["assumption_values"][0])>=0

@pytest.mark.parametrize("case",["reversed","bad_degree","bool_power","bad_relation","bad_coefficient","too_many_assumptions","bad_dimension","missing"])
def test_invalid_request(case):
    d=request(relation("ge",((2,),1)))
    if case=="reversed":d["domain"]=[["1","0"]]
    elif case=="bad_degree":d["claim"]["terms"][0]["powers"]=[5]
    elif case=="bool_power":d["claim"]["terms"][0]["powers"]=[True]
    elif case=="bad_relation":d["claim"]["relation"]="gt"
    elif case=="bad_coefficient":d["claim"]["terms"][0]["coefficient"]="1/0"
    elif case=="too_many_assumptions":d["assumptions"]=[d["claim"]]*5
    elif case=="bad_dimension":d["domain"]=[["0","1"]]*5
    else:del d["claim"]
    with pytest.raises(ValueError):find(d)

def test_tamper():
    r=find(request(relation("ge",((2,),1))))
    r["status"]="counterexample_verified"
    with pytest.raises(ValueError,match="checksum"):reproduce(r)
