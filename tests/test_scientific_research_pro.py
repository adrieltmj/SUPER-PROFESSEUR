import pytest
from super_professeur.scientific_tool_registry import execute

def test_allocation():
    pytest.importorskip("cvxpy")
    r=execute("newton.constrained_allocation",{"target":[2,4],"total":4})["result"]
    assert r["allocation"]==pytest.approx([1,3],abs=1e-5)
    assert r["sum_residual"]<1e-5

def test_uncertainty():
    pytest.importorskip("uncertainties")
    r=execute("veritas.uncertainty",{"a":2,"a_std":.1,"b":3,"b_std":.2})["result"]
    assert r["nominal"]==6
    assert r["standard_uncertainty"]==pytest.approx(.5)

def test_bayesian():
    pytest.importorskip("pymc")
    r=execute("newton.bayesian",{"successes":7,"trials":10})["result"]
    assert (r["alpha"],r["beta"])==(8,4)
    assert r["mean"]==pytest.approx(2/3)
    assert r["credible_interval_95"][0]<r["mean"]<r["credible_interval_95"][1]

def test_precision():
    pytest.importorskip("mpmath")
    r=execute("newton.precision_sqrt",{"value":"2","digits":50})["result"]
    assert r["value"].startswith("1.4142135623730950488016887242096980785696718753769")

def test_invalid_inputs():
    pytest.importorskip("mpmath")
    with pytest.raises(ValueError):
        execute("newton.precision_sqrt",{"value":"-2"})
    with pytest.raises(ValueError):
        execute("newton.precision_sqrt",{"value":"2","digits":10000})
