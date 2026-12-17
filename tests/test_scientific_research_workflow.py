import pytest
from super_professeur.scientific_tool_registry import catalog,execute
from super_professeur.scientific_research_workflow import polynomial_research

def data(xs):
    return [(x,2*x*x-3*x+1) for x in xs]

def test_catalog():
    rows=catalog()
    assert len(rows)==36
    assert len({r["ident"] for r in rows})==len(rows)
    assert [r["ident"] for r in rows if r["network"]]==["prometheus.search","prometheus.openalex","prometheus.arxiv"]

def test_exact_identity_and_receipt():
    args={"left":[1,2],"right":[1,2,0]}
    a=execute("newton.identity",args)
    b=execute("newton.identity",args)
    assert a["result"]["status"]=="polynomial_identity_proven"
    assert a["input_sha256"]==b["input_sha256"]
    assert a["output_sha256"]==b["output_sha256"]
    assert not a["scientific_claim_certified"]

def test_permissions_and_parameters():
    with pytest.raises(PermissionError):
        execute("prometheus.search",{"query":"physics"})
    with pytest.raises(ValueError):
        execute("shell",{})
    with pytest.raises(ValueError):
        execute("cosmos.decay",{"rate":1,"initial":1,"unexpected":True})

def test_simulation():
    result=execute("cosmos.decay",{"rate":1,"initial":1})["result"]
    assert result["convergence_observed"]
    assert not result["physical_validation"]

def test_end_to_end_research():
    result=polynomial_research(data(range(8)),data(range(8,11)),data(range(11,14)))
    assert result["status"]=="candidate_reproduced_on_supplied_data"
    assert result["coefficients"]==["1","-3","2"]
    assert len(result["receipts"])==2
    assert not result["novelty_verified"]
    assert not result["teaching_as_fact_authorized"]

def test_reproduction_failure():
    result=polynomial_research(data(range(8)),data(range(8,11)),[(11,0),(12,0),(13,0)])
    assert result["status"]=="candidate_rejected"

def test_leakage():
    with pytest.raises(ValueError,match="disjoint"):
        polynomial_research(data(range(8)),data(range(8,11)),data(range(10,13)))

def test_holdout_failure():
    result=polynomial_research(data(range(8)),[(8,0),(9,0),(10,0)],data(range(11,14)))
    assert result["status"]=="heldout_rejected"
    assert len(result["receipts"])==1
