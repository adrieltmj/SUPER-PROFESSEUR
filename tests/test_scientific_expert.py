import pytest
from super_professeur.scientific_tool_registry import execute

def test_optimization():
    pytest.importorskip("optuna")
    r=execute("newton.optimize",{"target":[2],"trials":80,"seed":42})["result"]
    assert r["objective"]<0.1
    assert r["trials"]==80
    assert not r["global_optimum_proven"]

def test_parallax():
    pytest.importorskip("astropy")
    r=execute("cosmos.parallax",{"parallax_mas":100})["result"]
    assert r["parsecs"]==pytest.approx(10)
    assert r["light_years"]==pytest.approx(32.6156,rel=1e-4)

def test_units():
    pytest.importorskip("pint")
    r=execute("newton.units",{"value":72,"source":"kilometer/hour","target":"meter/second"})["result"]
    assert r["value"]==pytest.approx(20)
    with pytest.raises(ValueError,match="incompatible"):
        execute("newton.units",{"value":1,"source":"meter","target":"second"})

def test_graph():
    pytest.importorskip("networkx")
    r=execute("newton.shortest_path",{"edges":[["a","b",2],["b","c",3],["a","c",8]],"source":"a","target":"c"})["result"]
    assert r["path"]==["a","b","c"] and r["cost"]==5

def test_predictive_regression():
    pytest.importorskip("sklearn")
    a=[[x,2*x+1] for x in range(20)]
    b=[[x,2*x+1] for x in range(20,25)]
    r=execute("genesis.predict",{"training":a,"holdout":b})["result"]
    assert r["mae"]<.1
    assert not r["independent_validation"]
    with pytest.raises(ValueError,match="overlapping"):
        execute("genesis.predict",{"training":a,"holdout":a})

def test_invalid_parallax():
    pytest.importorskip("astropy")
    with pytest.raises(ValueError):
        execute("cosmos.parallax",{"parallax_mas":0})
