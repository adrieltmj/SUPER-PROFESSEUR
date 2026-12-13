from copy import deepcopy
import pytest
from super_professeur.genesis_dimensions import discover_dimensioned,reproduce,required_dimension

def request(points,fn,units,out,coeff,degree=3,max_terms=3,tolerance="0"):
    rows=[{"x":[str(v) for v in x],"y":str(fn(*x))} for x in points]
    return {"experiment":{"variables":len(units),"degree":degree,"max_terms":max_terms,"tolerance":tolerance,
                          "observations":{"train":rows[:-4],"validation":rows[-4:-2],"test":rows[-2:]}},
            "input_units":units,"output_unit":out,"coefficient_units":coeff}

def test_speed_unit_conversion():
    r=discover_dimensioned(request([(i,) for i in range(1,11)],lambda t:12000*t,["min"],"cm",["m/s"]))
    assert r["selected_model"]==[{"powers":[1],"coefficient_si":"2","coefficient":"2","coefficient_unit":"m/s","coefficient_dimension":[1,0,-1]}]
    assert r["search"]["eligible_monomials"]==1
    assert r["search"]["rejected_monomials"]==3
    assert r["mse_output_unit_squared"]=={"train":"0","validation":"0","test":"0"}
    assert r["dimension_checked"] and not r["physical_validation"]
    assert reproduce(r)["matches"]

def test_kinetic_energy():
    pts=[(1,1),(2,1),(1,2),(3,2),(2,3),(4,2),(3,3),(5,1),(2,4),(4,3)]
    data=request(pts,lambda m,v:__import__("fractions").Fraction(m*v*v,2),["kg","m/s"],"J",["1"])
    r=discover_dimensioned(data)
    assert r["selected_model"]==[{"powers":[1,2],"coefficient_si":"1/2","coefficient":"1/2","coefficient_unit":"1","coefficient_dimension":[0,0,0]}]
    assert r["mse_si_squared"]["test"]=="0" and r["search"]["eligible_monomials"]==1

def test_incompatible_dimensions_abstain():
    r=discover_dimensioned(request([(i,) for i in range(1,11)],lambda t:2*t,["s"],"kg",["m/s"]))
    assert r["status"]=="no_admissible_identifiable_model"
    assert r["selected_model"] is None and not r["dimension_checked"]
    assert not r["within_preregistered_rmse_tolerance"]

def test_singular_eligible_design_abstains():
    pts=[(0,i) for i in range(1,11)]
    r=discover_dimensioned(request(pts,lambda m,v:0,["kg","m/s"],"J",["1"]))
    assert r["selected_model"] is None and r["search"]["singular_supports"]==1

def test_units_and_tolerance():
    data=request([(i,) for i in range(1,11)],lambda t:12000*t,["min"],"cm",["km/h"],tolerance="1")
    data["experiment"]["observations"]["test"][0]["y"]="108001"
    r=discover_dimensioned(data)
    assert r["selected_model"][0]["coefficient"]=="36/5"
    assert r["mse_output_unit_squared"]["test"]=="1/2"
    assert r["mse_si_squared"]["test"]=="1/20000"
    assert r["within_preregistered_rmse_tolerance"]
    changed=deepcopy(data);changed["experiment"]["observations"]["test"][0]["y"]="999"
    other=discover_dimensioned(changed)
    assert other["selected_model"]==r["selected_model"]
    assert not other["within_preregistered_rmse_tolerance"]

def test_dimension_inference():
    assert required_dimension((1,2),[(0,1,0),(1,0,-1)],(2,1,-2))==(0,0,0)

@pytest.mark.parametrize("key,value",[("input_units",[]),("input_units",["unknown"]),("output_unit","C"),("coefficient_units",[]),("coefficient_units",["m/s","km/h"]),("coefficient_units",[True])])
def test_invalid_declarations(key,value):
    data=request([(i,) for i in range(1,11)],lambda t:2*t,["s"],"m",["m/s"])
    data[key]=value
    with pytest.raises(ValueError):discover_dimensioned(data)

def test_zero_model_and_report_integrity():
    data=request([(i,) for i in range(1,11)],lambda t:0,["s"],"m",["m/s"])
    r=discover_dimensioned(data)
    assert r["selected_model"][0]["coefficient"]=="0"
    assert r["selected_model"][0]["coefficient_unit"]=="m"
    assert r["dimension_checked"]
    r["selected_model"][0]["coefficient"]="9"
    with pytest.raises(ValueError,match="checksum"):reproduce(r)
