import pytest
from super_professeur.sapiens_symbolic import polynomial_identity,transform,quadratic,linear_proof

def test_identity():
    assert polynomial_identity(["1","2","1"],["1","2","1","0"])["identical"]
    r=polynomial_identity(["1","2","1"],["1","2","2"])
    assert not r["identical"] and r["counterexample"]["x"]==1

def test_product():
    assert transform("multiply",["1","1"],["1","-1"])["coefficients"]==["1","0","-1"]
    assert transform("multiply",["1/2","2"],["2","3"])["coefficients"]==["1","11/2","6"]

def test_derivative():
    assert transform("derivative",["1","2","3","4"])["coefficients"]==["2","6","12"]
    assert transform("derivative",["5"])["coefficients"]==["0"]

def test_add():
    assert transform("add",["1","2"],["-1","-2","3"])["coefficients"]==["0","0","3"]

@pytest.mark.parametrize("a,b,c,kind,roots",[
("1","-5","6","two_rational_roots",["2","3"]),
("1","-2","1","double_root",["1"]),
("-1","0","4","two_rational_roots",["-2","2"]),
("1","0","1","no_real_roots",None),
("1","0","-2","two_irrational_real_roots",None)])
def test_quadratic(a,b,c,kind,roots):
    r=quadratic(a,b,c)
    assert r["verified"] and r["kind"]==kind
    if roots is not None:assert r["roots"]==roots

def test_irrational():
    r=quadratic("2","4","1")
    assert r["center"]=="-1" and r["radius_squared"]=="1/2"

def test_proof():
    r=linear_proof(["2","6","14"],[{"operation":"add_both","value":"-6","state":["2","0","8"]},{"operation":"divide_both","value":"2","state":["1","0","4"]}])
    assert r["status"]=="proved" and r["solution"]=="4"

def test_wrong_proof():
    r=linear_proof(["2","6","14"],[{"operation":"add_both","value":"-6","state":["2","0","9"]}])
    assert not r["verified"] and r["failed_step"]==1

def test_incomplete():
    r=linear_proof(["2","6","14"],[{"operation":"add_both","value":"-6","state":["2","0","8"]}])
    assert r["status"]=="valid_but_incomplete"

@pytest.mark.parametrize("op",["multiply_both","divide_both"])
def test_zero_not_reversible(op):
    with pytest.raises(ValueError):linear_proof(["2","6","14"],[{"operation":op,"value":"0","state":["0","0","0"]}])

@pytest.mark.parametrize("values",[[],["1"]*14,["NaN"],["1/0"],["9999999999999"]])
def test_polynomial_bounds(values):
    with pytest.raises(ValueError):transform("derivative",values)

def test_degree_limit():
    with pytest.raises(ValueError):transform("multiply",["1"]*13,["1"]*2)
