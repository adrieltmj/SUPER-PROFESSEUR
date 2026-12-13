from fractions import Fraction
from itertools import product
import pytest
from super_professeur.genesis_optimization import optimize,reproduce,MAX_BOXES

def terms(*items):
    return [{"powers":list(p),"coefficient":str(c)} for p,c in items]

def request(objective,domain=None,constraints=None,sense="minimize",tolerance="0",points=None):
    return {"domain":domain or [["-1","1"]],"constraints":constraints or [],"objective":objective,
            "sense":sense,"tolerance":tolerance,"feasible_points":points or []}

def test_exact_minimum_and_replay():
    r=optimize(request(terms(((2,),1))))
    assert r["status"]=="exact_optimum_certified" and r["best_feasible_point"]==["0"]
    assert r["optimum_bounds"]=={"lower":"0","upper":"0"}
    assert r["absolute_optimality_gap"]=="0" and reproduce(r)["matches"]
    assert not r["physical_feasibility_verified"] and not r["independently_validated"]

def test_exact_maximum():
    r=optimize(request(terms(((1,1),1)),domain=[["-2","3"],["-1","4"]],sense="maximize"))
    assert r["best_feasible_point"]==["3","4"]
    assert r["optimum_bounds"]=={"lower":"12","upper":"12"}

def test_constraint_and_seed():
    # x>=1/3, minimize x^2. Known feasible endpoint is not on the dyadic grid.
    r=optimize(request(terms(((2,),1)),domain=[["0","1"]],
                      constraints=[{"relation":"ge","terms":terms(((1,),1),((0,),"-1/3"))}],
                      tolerance="1/100",points=[["1/3"]]))
    assert r["status"] in ("exact_optimum_certified","tolerance_certified")
    assert r["best_feasible_objective"]=="1/9"
    assert Fraction(r["optimum_bounds"]["lower"])<=Fraction(1,9)
    assert Fraction(r["absolute_optimality_gap"])<=Fraction(1,100)

def test_infeasible_and_no_rational_witness_are_distinct():
    impossible=request(terms(((1,),1)),constraints=[{"relation":"ge","terms":terms(((0,),-1))}])
    r=optimize(impossible)
    assert r["status"]=="infeasible_on_declared_domain" and r["best_feasible_point"] is None
    unknown=request(terms(((1,),1)),domain=[["0","1"]],
                    constraints=[{"relation":"eq","terms":terms(((2,),1),((0,),"-1/2"))}])
    r=optimize(unknown)
    assert r["status"]=="no_feasible_witness" and r["best_feasible_point"] is None
    assert r["optimum_bounds"]["lower"] is not None and r["optimum_bounds"]["upper"] is None
    assert not r["mathematical_optimum_certified"]

def test_bounded_approximation_brackets_exact_answer():
    # x^2-x has optimum -1/4. Natural interval bounds converge conservatively.
    r=optimize(request(terms(((2,),1),((1,),-1)),domain=[["0","1"]]))
    assert r["status"]=="bounded_approximation"
    assert Fraction(r["optimum_bounds"]["lower"])<=Fraction(-1,4)<=Fraction(r["optimum_bounds"]["upper"])
    assert r["search"]["visited_boxes"]<=MAX_BOXES
    assert not r["within_declared_optimality_tolerance"]

def test_maximization_inexact_bound_direction():
    r=optimize(request(terms(((2,),-1),((1,),1)),domain=[["0","1"]],sense="maximize"))
    assert Fraction(r["optimum_bounds"]["lower"])<=Fraction(1,4)<=Fraction(r["optimum_bounds"]["upper"])
    assert Fraction(r["absolute_optimality_gap"])==Fraction(r["optimum_bounds"]["upper"])-Fraction(r["optimum_bounds"]["lower"])

def test_partition_covers_grid():
    r=optimize(request(terms(((2,0),1),((1,1),-1)),domain=[["0","1"],["0","1"]],tolerance="1/10"))
    boxes=[[(Fraction(lo),Fraction(hi)) for lo,hi in leaf["box"]] for leaf in r["certificate_leaves"]]
    for point in product([Fraction(i,8) for i in range(9)],repeat=2):
        assert any(all(lo<=v<=hi for v,(lo,hi) in zip(point,b)) for b in boxes)
    assert Fraction(r["optimum_bounds"]["lower"])<=Fraction(-1,4)<=Fraction(r["optimum_bounds"]["upper"])

@pytest.mark.parametrize("case",["bad_sense","bad_tolerance","bad_degree","bad_seed","infeasible_seed","duplicate_seed","missing","reversed"])
def test_bad_requests(case):
    d=request(terms(((2,),1)))
    if case=="bad_sense":d["sense"]="unknown"
    elif case=="bad_tolerance":d["tolerance"]="-1"
    elif case=="bad_degree":d["objective"][0]["powers"]=[5]
    elif case=="bad_seed":d["feasible_points"]=[["2"]]
    elif case=="infeasible_seed":
        d["constraints"]=[{"relation":"ge","terms":terms(((1,),1))}]
        d["feasible_points"]=[["-1"]]
    elif case=="duplicate_seed":d["feasible_points"]=[["0"],["0/2"]]
    elif case=="missing":del d["constraints"]
    else:d["domain"]=[["1","-1"]]
    with pytest.raises(ValueError):optimize(d)

def test_tamper():
    r=optimize(request(terms(((2,),1))))
    r["best_feasible_objective"]="999"
    with pytest.raises(ValueError,match="checksum"):reproduce(r)
