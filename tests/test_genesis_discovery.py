from copy import deepcopy
from fractions import Fraction
import pytest
from super_professeur.genesis_discovery import discover,reproduce,basis,fit,solve

def dataset(function,*,variables=1,degree=3,max_terms=3,tolerance="0",points=None):
    points=points or [(x,) for x in range(-5,5)]
    rows=[{"x":[str(v) for v in x],"y":str(function(*x))} for x in points]
    return {"variables":variables,"degree":degree,"max_terms":max_terms,"tolerance":tolerance,
            "observations":{"train":rows[:-4],"validation":rows[-4:-2],"test":rows[-2:]}}

def test_exact_unknown_coefficients():
    r=discover(dataset(lambda x: 7*x*x-3*x+2))
    assert r["selected_model"]==[{"powers":[0],"coefficient":"2"},{"powers":[1],"coefficient":"-3"},{"powers":[2],"coefficient":"7"}]
    assert r["mse"]=={"train":"0","validation":"0","test":"0"}
    assert r["within_preregistered_rmse_tolerance"]
    assert not r["scientific_discovery_verified"] and not r["eligible_for_teaching_as_fact"]
    assert reproduce(r)["matches"]

def test_two_variable_relation():
    pts=[(0,0),(1,0),(0,1),(1,1),(2,1),(1,2),(2,3),(-1,2),(3,-1),(4,2),(2,4),(3,3)]
    r=discover(dataset(lambda x,y: 3*x*y+2*y-4,variables=2,points=pts))
    assert r["mse"]["test"]=="0"
    assert r["selected_model"]==[{"powers":[0,0],"coefficient":"-4"},{"powers":[0,1],"coefficient":"2"},{"powers":[1,1],"coefficient":"3"}]
    assert r["search"]["attempted_supports"]==175

def test_test_labels_cannot_change_selection():
    data=dataset(lambda x: 5*x+1)
    good=discover(data)
    changed=deepcopy(data)
    changed["observations"]["test"][0]["y"]="999"
    bad=discover(changed)
    assert good["selected_model"]==bad["selected_model"]
    assert good["search"]==bad["search"]
    assert good["proposed_experiment"]==bad["proposed_experiment"]
    assert bad["status"]=="candidate_not_supported"
    assert bad["mse"]["test"]!="0"

def test_noisy_data_and_tolerance():
    data=dataset(lambda x: 4*x+1,degree=1,max_terms=2,tolerance="1/10")
    data["observations"]["validation"][0]["y"]=str(Fraction(data["observations"]["validation"][0]["y"])+Fraction(1,20))
    r=discover(data)
    assert r["within_preregistered_rmse_tolerance"]
    assert r["mse"]["validation"]=="1/800"

def test_singular_design_is_not_fabricated():
    assert solve([[Fraction(1),Fraction(1)],[Fraction(1),Fraction(1)]],[Fraction(2),Fraction(2)]) is None
    pts=[(x,x) for x in range(10)]
    r=discover(dataset(lambda x,y:2*x,variables=2,degree=1,max_terms=2,points=pts))
    assert r["status"]=="ambiguous_candidates"
    assert r["search"]["singular_supports"]>0
    assert r["search"]["equal_validation_alternatives"]>0
    assert r["proposed_experiment"] and r["proposed_experiment"]["requires_new_measurement"]

def test_constant_and_zero():
    for value in (0,4):
        r=discover(dataset(lambda x:value))
        assert r["selected_model"]==[{"powers":[0],"coefficient":str(value)}]
        assert r["mse"]["test"]=="0"

@pytest.mark.parametrize("change",["overlap","bad_number","too_large","bad_degree","bad_tolerance","missing_split","boolean","wrong_dimension"])
def test_validation(change):
    data=dataset(lambda x:x)
    if change=="overlap":data["observations"]["test"][0]["x"]=data["observations"]["train"][0]["x"]
    elif change=="bad_number":data["observations"]["train"][0]["y"]="1/0"
    elif change=="too_large":data["observations"]["train"][0]["y"]="1000001"
    elif change=="bad_degree":data["degree"]=4
    elif change=="bad_tolerance":data["tolerance"]="-1"
    elif change=="missing_split":del data["observations"]["test"]
    elif change=="boolean":data["variables"]=True
    else:data["observations"]["train"][0]["x"]=["1","2"]
    with pytest.raises(ValueError):discover(data)

def test_tamper_detection():
    r=discover(dataset(lambda x:x*x))
    r["selected_model"][0]["coefficient"]="999"
    with pytest.raises(ValueError,match="checksum"):reproduce(r)
