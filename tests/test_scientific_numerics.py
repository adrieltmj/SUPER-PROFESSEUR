import pytest
from super_professeur.scientific_tool_registry import execute

def test_derivative():
    pytest.importorskip("sympy")
    r=execute("newton.derivative",{"coefficients":[1,2,3]})["result"]
    assert r["coefficients"]==["2","6"]

def test_linear_system():
    pytest.importorskip("numpy")
    r=execute("newton.linear_solve",{"matrix":[[2,1],[1,-1]],"vector":[5,1]})["result"]
    assert r["solution"]==pytest.approx([2,1])
    assert r["residual_norm"]<1e-10

def test_singular_rejected():
    pytest.importorskip("numpy")
    with pytest.raises(ValueError):
        execute("newton.linear_solve",{"matrix":[[1,2],[2,4]],"vector":[3,6]})

def test_oscillator():
    pytest.importorskip("scipy")
    r=execute("cosmos.oscillator",{"frequency":2,"initial_position":1,"initial_velocity":0})["result"]
    assert len(r["position"])==101
    assert r["max_analytic_error"]<1e-6
    assert not r["physical_validation"]

def test_logic():
    pytest.importorskip("z3")
    a={"variables":["a","b","c"],"implications":[["a","b"],["b","c"]],"facts":["a"],"target":"c"}
    assert execute("veritas.entailment",a)["result"]["status"]=="entailed"
    a["facts"]=["c"]
    a["target"]="a"
    assert execute("veritas.entailment",a)["result"]["status"]=="not_entailed"

def test_regression():
    pytest.importorskip("statsmodels")
    r=execute("newton.regression",{"x":[1,2,3,4,5],"y":[3,5,7,9,11]})["result"]
    assert r["slope"]==pytest.approx(2)
    assert r["intercept"]==pytest.approx(1)
    assert r["r_squared"]==pytest.approx(1)
    assert not r["causality_proven"]
