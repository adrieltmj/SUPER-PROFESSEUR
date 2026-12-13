from copy import deepcopy
from itertools import product
import pytest
from super_professeur.genesis_multivariate import discover,reproduce,parse,search

def dataset(n,fn,degree=2,terms=2):
    train=list(product((-1,1),repeat=n))
    validation=[tuple([2]+[1]* (n-1)),tuple([1,2]+[-1]*(n-2)),tuple([-2]+[1]*(n-1))]
    test=[tuple([3]+[-1]*(n-1)),tuple([-1,3]+[1]*(n-2)),tuple([0]+[2]*(n-1))]
    def rows(points):
        return [{"x":[str(v) for v in x],"y":str(fn(*x))} for x in points]
    return {"variables":n,"degree":degree,"max_terms":terms,"tolerance":"0",
            "observations":{"train":rows(train),"validation":rows(validation),"test":rows(test)}}

def test_exact_interaction_and_reproduction():
    r=discover(dataset(3,lambda x,y,z:2*x*y+3*z))
    assert r["mse"]=={"train":"0","validation":"0","test":"0"}
    assert {tuple(t["powers"]):t["coefficient"] for t in r["selected_model"]}=={(1,1,0):"2",(0,0,1):"3"}
    assert r["search"]["exhaustive"] and r["search"]["attempted_supports"]==55
    assert r["search"]["unexamined_supports"]==0
    assert reproduce(r)["matches"]
    assert not r["scientific_discovery_verified"] and not r["eligible_for_teaching_as_fact"]

def test_four_variable_beam_and_budget():
    r=discover(dataset(4,lambda a,b,c,d:5*a*b+3*c*d+2*c,degree=2,terms=3))
    assert r["mse"]["test"]=="0"
    assert {tuple(t["powers"]):t["coefficient"] for t in r["selected_model"]}=={(1,1,0,0):"5",(0,0,1,1):"3",(0,0,1,0):"2"}
    assert not r["search"]["exhaustive"]
    assert 0<r["search"]["attempted_supports"]<=512
    assert r["search"]["unexamined_supports"]>0
    assert r["search"]["possible_supports"]==575

def test_test_labels_not_used_for_selection():
    data=dataset(3,lambda x,y,z:2*x*y+3*z)
    good=discover(data)
    changed=deepcopy(data);changed["observations"]["test"][0]["y"]="999"
    bad=discover(changed)
    for key in ("selected_model","search","alternative","proposed_experiment"):
        assert good[key]==bad[key]
    assert bad["status"]=="candidate_not_supported"

def test_expansion_not_controlled_by_validation_labels():
    data=dataset(4,lambda a,b,c,d:5*a*b+3*c*d+2*c,degree=2,terms=3)
    n,deg,t,_,g=parse(data)
    a,_,stats=search(g["train"],g["validation"],n,deg,t)
    other=[(x,y+100) for x,y in g["validation"]]
    b,_,other_stats=search(g["train"],other,n,deg,t)
    assert set(a)==set(b) and stats==other_stats

def test_measurement_excludes_all_existing_inputs():
    data=dataset(3,lambda x,y,z:2*x*y+3*z)
    r=discover(data)
    p=r["proposed_experiment"]
    if p:
        from fractions import Fraction
        seen={tuple(Fraction(v) for v in row["x"]) for rows in data["observations"].values() for row in rows}
        assert tuple(Fraction(v) for v in p["x"]) not in seen
        assert Fraction(p["absolute_difference"])>0

def test_zero_and_singular_design():
    r=discover(dataset(3,lambda x,y,z:0))
    assert r["mse"]["test"]=="0"
    assert r["selected_model"]==[{"powers":[0,0,0],"coefficient":"0"}]
    assert r["search"]["singular_supports"]>0

@pytest.mark.parametrize("case",["bad_n","bool","degree","terms","duplicate","oversize","denominator","negative_tolerance","missing_split"])
def test_invalid_inputs(case):
    data=dataset(3,lambda x,y,z:x+y)
    if case=="bad_n":data["variables"]=2
    elif case=="bool":data["variables"]=True
    elif case=="degree":data["degree"]=4
    elif case=="terms":data["max_terms"]=5
    elif case=="duplicate":data["observations"]["test"][0]["x"]=data["observations"]["train"][0]["x"]
    elif case=="oversize":data["observations"]["train"][0]["y"]="10001"
    elif case=="denominator":data["observations"]["train"][0]["y"]="1/1001"
    elif case=="negative_tolerance":data["tolerance"]="-1"
    else:del data["observations"]["validation"]
    with pytest.raises(ValueError):discover(data)

def test_corrupt_report():
    r=discover(dataset(3,lambda x,y,z:x+y))
    r["mse"]["test"]="999"
    with pytest.raises(ValueError,match="checksum"):reproduce(r)
