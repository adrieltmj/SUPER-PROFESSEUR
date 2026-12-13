from copy import deepcopy
import pytest
from super_professeur.genesis_causal import analyze,reproduce,validate_graph,backdoor_sets,d_separated

def example():
    rows=[]
    for z,x,n,success in [(False,False,10,1),(False,True,100,20),(True,False,100,80),(True,True,10,9)]:
        for y,count in [(False,n-success),(True,success)]:
            rows.append({"values":{"Z":z,"X":x,"Y":y},"count":count})
    return {"nodes":["Z","X","Y"],"edges":[["Z","X"],["Z","Y"],["X","Y"]],
            "measured":["Z","X","Y"],"treatment":"X","outcome":"Y","observations":rows}

def test_simpson_reversal_and_exact_adjustment():
    r=analyze(example())
    assert r["graph_analysis"]["minimal_sets"]==[["Z"]]
    assert r["crude_association"]["risk_difference"]=="-26/55"
    assert r["conditional_risk_difference"]=="1/10"
    assert r["adjusted_estimates"][0]["control_risk"]=="9/20"
    assert r["adjusted_estimates"][0]["treated_risk"]=="11/20"
    assert r["sign_reversal"] and not r["empirical_causality_verified"]
    assert reproduce(r)["matches"]

def test_latent_confounder_and_positivity():
    d=example();d["nodes"].append("U");d["edges"] += [["U","X"],["U","Y"]]
    r=analyze(d)
    assert r["status"]=="not_identified_by_backdoor" and r["conditional_risk_difference"] is None
    assert r["unmeasured_variables"]==["U"]
    d=example();d["observations"]=[r for r in d["observations"] if r["values"]["X"] or r["values"]["Z"]]
    r=analyze(d)
    assert r["status"]=="insufficient_overlap" and r["conditional_risk_difference"] is None
    assert r["adjusted_estimates"][0]["unsupported_strata"]==1

def test_mediator_exclusion():
    p=validate_graph(["X","M","Y"],[["X","M"],["M","Y"]])
    r=backdoor_sets(p,"X","Y",["X","M","Y"])
    assert r["minimal_sets"]==[[]] and r["valid_sets"]==[[]]
    assert r["excluded_treatment_descendants"]==["M"]

def test_collider_and_descendant_open_path():
    p=validate_graph(["X","U","C","V","Y","D"],[["U","X"],["U","C"],["V","C"],["V","Y"],["C","D"]])
    assert d_separated(p,"X","Y",[])
    assert not d_separated(p,"X","Y",["C"])
    assert not d_separated(p,"X","Y",["D"])
    r=backdoor_sets(p,"X","Y",["X","Y","C","D"])
    assert r["valid_sets"]==[[]]

def test_multiple_minimal_adjustments():
    p=validate_graph(["X","Y","A","B"],[["A","X"],["A","B"],["B","Y"],["X","Y"]])
    assert backdoor_sets(p,"X","Y",["X","Y","A","B"])["minimal_sets"]==[["A"],["B"]]

def test_deterministic_and_no_data_driven_graph_change():
    d=example();a=analyze(d)
    d["observations"].reverse()
    b=analyze(d)
    assert a["graph_analysis"]==b["graph_analysis"]
    assert a["adjusted_estimates"]==b["adjusted_estimates"]
    d["observations"][0]["count"]+=1
    c=analyze(d)
    assert a["graph_analysis"]==c["graph_analysis"]

@pytest.mark.parametrize("case",["cycle","duplicate_edge","unknown_edge","duplicate_node","bad_assignment","duplicate_row","bad_count","same_outcome","bad_measured","missing"])
def test_bad_requests(case):
    d=example()
    if case=="cycle":d["edges"].append(["Y","Z"])
    elif case=="duplicate_edge":d["edges"].append(["Z","X"])
    elif case=="unknown_edge":d["edges"].append(["U","X"])
    elif case=="duplicate_node":d["nodes"].append("Z")
    elif case=="bad_assignment":d["observations"][0]["values"]["Z"]=1
    elif case=="duplicate_row":d["observations"].append(deepcopy(d["observations"][0]))
    elif case=="bad_count":d["observations"][0]["count"]=True
    elif case=="same_outcome":d["outcome"]="X"
    elif case=="bad_measured":d["measured"].append("U")
    else:del d["observations"]
    with pytest.raises(ValueError):analyze(d)

def test_report_checksum():
    r=analyze(example());r["conditional_risk_difference"]="1"
    with pytest.raises(ValueError,match="checksum"):reproduce(r)
