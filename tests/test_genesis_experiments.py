from copy import deepcopy
from fractions import Fraction
from itertools import combinations
import pytest
from super_professeur.genesis_experiments import design,reproduce,separation,MAX_PLANS

def h(ident,coeffs,uncertainty="0"):
    return {"id":ident,"terms":[{"powers":[i],"coefficient":str(c)} for i,c in enumerate(coeffs)],"uncertainty":uncertainty}

def point(ident,x,cost=1,error="0"):
    return {"id":ident,"x":[str(x)],"cost":cost,"measurement_error":error}

def example():
    # A=0, B=x, C=1-x. At x=0 A/B agree; at x=1 A/C agree.
    return {"variables":1,"hypotheses":[h("A",[0]),h("B",[0,1]),h("C",[1,-1])],
            "candidates":[point("left",0),point("right",1),point("expensive",2,3)],
            "budget":2,"max_measurements":2}

def test_complementary_measurements_and_reproduction():
    r=design(example())
    assert r["status"]=="all_pairs_distinguished"
    assert r["selected_measurements"]==["left","right"] and r["total_cost"]==2
    assert len(r["distinguished_pairs"])==3 and not r["unresolved_pairs"]
    assert not r["experiment_executed"] and not r["empirical_validation"]
    assert reproduce(r)["matches"]

def test_partial_budget_and_tie_break():
    d=example();d["budget"]=1
    r=design(d)
    assert r["status"]=="partially_distinguishing_plan"
    assert r["selected_measurements"]==["left"]
    assert r["unresolved_pairs"]==[["A","B"]]

def test_touching_intervals_not_separated():
    d={"variables":1,"hypotheses":[h("A",[0],"1/4"),h("B",[1],"1/4")],
       "candidates":[point("touch",0,error="1/4")],"budget":1,"max_measurements":1}
    r=design(d)
    assert r["status"]=="no_discriminating_plan" and r["total_cost"]==0
    assert r["indistinguishable_on_candidate_grid"]==[["A","B"]]
    d["candidates"][0]["measurement_error"]="1/5"
    r=design(d)
    assert r["status"]=="all_pairs_distinguished"
    assert r["candidates"][0]["pair_gaps"][0]["gap"]=="1/10"

def test_no_plan_affordable_and_identical_models():
    d=example();d["candidates"]=[point("only",2,3)]
    r=design(d)
    assert not r["selected_measurements"] and r["search"]["affordable_plans"]==1
    assert r["indistinguishable_on_candidate_grid"]==[]
    d["hypotheses"]=[h("A",[2]),h("B",[2])]
    assert design(d)["indistinguishable_on_candidate_grid"]==[["A","B"]]

def test_cost_priority_and_order_invariance():
    d=example();d["budget"]=4
    r=design(d)
    assert r["selected_measurements"]==["left","right"]
    d["candidates"].reverse();d["hypotheses"].reverse()
    other=design(d)
    for key in ("selected_measurements","total_cost","distinguished_pairs","candidates","search"):
        assert r[key]==other[key]

def test_maximum_search_and_minimum_cost():
    d=example()
    d["candidates"]=[point("p"+str(i),i) for i in range(16)]
    d["budget"]=4;d["max_measurements"]=4
    r=design(d)
    assert r["search"]["plans_examined"]==MAX_PLANS==2517
    assert r["status"]=="all_pairs_distinguished" and r["total_cost"]==1

def test_exact_interval_gap():
    F=Fraction
    assert separation((F(0),F(1)),(F(1),F(2)))==0
    assert separation((F(2),F(3)),(F(0),F(1)))==1

@pytest.mark.parametrize("case",["duplicate_id","duplicate_point","bad_cost","bad_error","bad_budget","bad_limit","bad_variables","bad_terms","missing","duplicate_hypothesis","bad_uncertainty"])
def test_invalid_requests(case):
    d=example()
    if case=="duplicate_id":d["candidates"][1]["id"]="left"
    elif case=="duplicate_point":d["candidates"][1]["x"]=["0/2"]
    elif case=="bad_cost":d["candidates"][0]["cost"]=True
    elif case=="bad_error":d["candidates"][0]["measurement_error"]="-1"
    elif case=="bad_budget":d["budget"]=0
    elif case=="bad_limit":d["max_measurements"]=5
    elif case=="bad_variables":d["variables"]=True
    elif case=="bad_terms":d["hypotheses"][0]["terms"][0]["powers"]=[5]
    elif case=="duplicate_hypothesis":d["hypotheses"][1]["id"]="A"
    elif case=="bad_uncertainty":d["hypotheses"][0]["uncertainty"]="1/0"
    else:del d["budget"]
    with pytest.raises(ValueError):design(d)

def test_report_integrity():
    r=design(example());r["total_cost"]=0
    with pytest.raises(ValueError,match="checksum"):reproduce(r)
