from copy import deepcopy
from fractions import Fraction
from itertools import product
import pytest
from super_professeur.genesis_dimensional_multivariate import discover,reproduce
from super_professeur.genesis_multivariate import search,parse

def example(n=3):
    train=list(product((1,2),repeat=n))
    val=[(3,1,*([1]*(n-2))),(1,3,*([2]*(n-2))),(2,1,*([3]*(n-2)))]
    test=[(4,1,*([2]*(n-2))),(1,4,*([1]*(n-2))),(2,2,*([4]*(n-2)))]
    def rows(points):
        return [{"x":[str(x[0]*1000),*map(str,x[1:])],
                 "y":str(x[0]*x[1]*(sum(x[2:])))} for x in points]
    return {"experiment":{"variables":n,"degree":3,"max_terms":n-2,"tolerance":"0",
                           "observations":{"train":rows(train),"validation":rows(val),"test":rows(test)}},
            "input_units":["g","m/s^2",*(["1"]*(n-2))],"output_unit":"N","coefficient_units":["1"]}

def test_three_variable_units_and_interaction():
    r=discover(example())
    assert r["status"]=="candidate_supported_on_supplied_data"
    assert r["selected_model"]==[{"powers":[1,1,1],"coefficient_si":"1","coefficient":"1",
                                  "coefficient_unit":"1","coefficient_dimension":[0,0,0]}]
    assert r["search"]["eligible_monomials"]==2
    assert r["search"]["rejected_monomials"]==18
    assert r["search"]["attempted_supports"]==2 and r["search"]["exhaustive"]
    assert r["mse_output_unit_squared"]=={"train":"0","validation":"0","test":"0"}
    assert not r["physical_validation"] and reproduce(r)["matches"]

def test_four_variables_and_two_terms():
    r=discover(example(4))
    assert r["mse_si_squared"]["test"]=="0"
    assert {tuple(t["powers"]):t["coefficient"] for t in r["selected_model"]}=={(1,1,1,0):"1",(1,1,0,1):"1"}
    assert r["search"]["eligible_monomials"]==3
    assert r["search"]["attempted_supports"]==6
    assert all(t["coefficient_dimension"]==[0,0,0] for t in r["selected_model"])

def test_incompatible_units_and_singular_supports():
    d=example();d["output_unit"]="s"
    r=discover(d)
    assert r["status"]=="no_admissible_identifiable_model" and r["search"]["attempted_supports"]==0
    d=example()
    # Make the mass zero while preserving unique 3D inputs.
    for part,rows in d["experiment"]["observations"].items():
        for i,row in enumerate(rows):
            row["x"]=["0",str({"train":0,"validation":20,"test":30}[part]+i+1),"1"]
            row["y"]="0"
    r=discover(d)
    assert r["selected_model"] is None and r["search"]["singular_supports"]==2
    assert not r["dimension_checked"]

def test_test_labels_do_not_change_selection():
    d=example(4);a=discover(d)
    changed=deepcopy(d);changed["experiment"]["observations"]["test"][0]["y"]="999"
    b=discover(changed)
    for key in ("selected_model","alternative","search","proposed_experiment"):
        assert a.get(key)==b.get(key)
    assert b["status"]=="candidate_not_supported"

def test_no_already_observed_measurements():
    d=example(4);r=discover(d)
    p=r.get("proposed_experiment")
    assert p is not None
    seen={tuple(Fraction(v) for v in row["x"]) for rows in d["experiment"]["observations"].values() for row in rows}
    assert tuple(Fraction(v) for v in p["x"]) not in seen
    assert not p["already_in_test_inputs"]

def test_restricted_search_heuristic_budget():
    # All dimensionless: the full degree-two basis has 15 monomials.
    train=list(product((-1,1),repeat=4))
    rows=[(tuple(map(Fraction,x)),Fraction(5*x[0]*x[1]+3*x[2]*x[3]+2*x[2])) for x in train]
    validation=[((Fraction(2),Fraction(1),Fraction(1),Fraction(1)),Fraction(15))]
    allowed=[p for p in product(range(3),repeat=4) if sum(p)<=2]
    models,metrics,stats=search(rows,validation,4,2,3,allowed_powers=allowed)
    assert models and stats["possible_supports"]==575
    assert not stats["exhaustive"] and stats["attempted_supports"]<=512
    with pytest.raises(ValueError):search(rows,validation,4,2,3,allowed_powers=[(4,0,0,0)])

@pytest.mark.parametrize("key,value",[("input_units",["g"]),("output_unit","unknown"),("coefficient_units",["1","%"]),("coefficient_units",[])])
def test_invalid_units(key,value):
    d=example();d[key]=value
    with pytest.raises(ValueError):discover(d)

def test_checksum():
    r=discover(example());r["selected_model"][0]["coefficient"]="999"
    with pytest.raises(ValueError,match="checksum"):reproduce(r)
