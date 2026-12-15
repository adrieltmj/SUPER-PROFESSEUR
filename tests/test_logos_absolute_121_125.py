import pytest
from super_professeur.logos_dimension_plan import execute
from super_professeur.logos_analogy import compare
from super_professeur.logos_counterfactual import analyze
from super_professeur.logos_bezout import gcd_certificate

def test_dimension_dag():
    inputs={"mass":{"value":"2","dimension":[1,0,0,0]},"velocity":{"value":"3","dimension":[0,1,-1,0]},"two":{"value":"2","dimension":[0,0,0,0]}}
    steps=[{"id":"energy","operation":"divide","left":"product","right":"two"},{"id":"product","operation":"multiply","left":"mass","right":"square"},{"id":"square","operation":"multiply","left":"velocity","right":"velocity"}]
    r=execute(inputs,steps,"energy")
    assert r["value"]=="9" and r["dimension"]==[1,2,-2,0]
    assert [s["id"] for s in r["trace"]]==["square","product","energy"]
    with pytest.raises(ValueError):execute(inputs,[{"id":"bad","operation":"add","left":"mass","right":"velocity"}],"bad")
    with pytest.raises(ValueError):execute(inputs,[{"id":"cycle","operation":"multiply","left":"cycle","right":"two"}],"cycle")

def test_analogy():
    checks=[{"source_x":"4","source_y":"8","target_x":"6","target_y":"18"}]
    r=compare({"x":"2","y":"4"},{"x":"3","y":"9"},checks,"5")
    assert r["all_checks_consistent"] and r["target_prediction"]=="15"
    checks[0]["target_y"]="17"
    assert compare({"x":"2","y":"4"},{"x":"3","y":"9"},checks,"5")["target_prediction"] is None

def test_counterfactual():
    r=analyze({"U":"1/2"},{"T":"U","Y":["xor","T","U"]},"Y","T")
    assert r["joint"]=={"00":"0","01":"1/2","10":"1/2","11":"0"}
    assert r["average_effect"]=="0"
    r=analyze({"U":"1/2"},{"T":"U","Y":["xor","T","U"]},"Y","T",{"T":False})
    assert r["probability_benefit"]=="1" and r["average_effect"]=="1"

def test_bezout():
    r=gcd_certificate(["-1","0","1"],["-1","1"])
    assert r["gcd"]==["-1","1"] and r["bezout_identity_verified"]
    assert gcd_certificate(["1","0","1"],["1","1"])["gcd"]==["1"]
    assert gcd_certificate(["0"],["2","2"])["gcd"]==["1","1"]
    with pytest.raises(ValueError):gcd_certificate(["0"],["0"])
