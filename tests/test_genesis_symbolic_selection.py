import pytest
from super_professeur.scientific_tool_registry import execute

def rows(start,stop):
    return [[i/10,2*(i/10)**2+3] for i in range(start,stop)]

def test_selection():
    pytest.importorskip("numpy")
    r=execute("genesis.select_models",{"training":rows(0,20),"validation":rows(20,30),"challenge":rows(30,40)})["result"]
    assert r["status"]=="consistent_on_supplied_challenge"
    assert r["selected"]["terms"]==["1","x","x^2"]
    assert r["selected"]["coefficients"]==pytest.approx([3,0,2],abs=1e-8)
    assert not r["novelty_verified"]

def test_refutation():
    pytest.importorskip("numpy")
    challenge=rows(30,40)
    challenge[0][1]+=1
    r=execute("genesis.select_models",{"training":rows(0,20),"validation":rows(20,30),"challenge":challenge})["result"]
    assert r["status"]=="refuted_on_challenge"
    assert len(r["counterexamples"])==1

def test_overlap():
    pytest.importorskip("numpy")
    with pytest.raises(ValueError,match="overlapping"):
        execute("genesis.select_models",{"training":rows(0,20),"validation":rows(10,30),"challenge":rows(30,40)})

def test_no_candidate():
    pytest.importorskip("numpy")
    validation=rows(20,30)
    validation[0][1]+=100
    r=execute("genesis.select_models",{"training":rows(0,20),"validation":validation,"challenge":rows(30,40)})["result"]
    assert r["status"]=="no_candidate"
    assert r["selected"] is None
