from copy import deepcopy
import pytest
from super_professeur.genesis_multicriteria import analyze,reproduce

def example():
    return {"criteria":[{"id":"cost","sense":"minimize","scale":["0","100"],"constraint":{"relation":"le","value":"70"}},
                        {"id":"accuracy","sense":"maximize","scale":["0","100"],"constraint":{"relation":"ge","value":"50"}}],
            "options":[{"id":"A","values":{"cost":["20","20"],"accuracy":["60","60"]}},
                       {"id":"B","values":{"cost":["50","50"],"accuracy":["90","90"]}},
                       {"id":"C","values":{"cost":["60","60"],"accuracy":["55","55"]}},
                       {"id":"D","values":{"cost":["75","80"],"accuracy":["90","100"]}}],
            "weights":None}

def test_tradeoffs_and_dominance():
    r=analyze(example())
    assert r["admissible"]==["A","B","C"] and r["excluded"]==["D"]
    assert r["midpoint_pareto"]["nondominated"]==["A","B"]
    assert r["robust_pareto"]["nondominated"]==["A","B"]
    assert r["selected_option"] is None
    assert r["status"]=="tradeoffs_without_declared_weights"
    assert reproduce(r)["matches"]

def test_explicit_weights_change_choice():
    d=example();d["weights"]={"cost":"4/5","accuracy":"1/5"}
    r=analyze(d)
    assert r["selected_option"]=="A"
    assert r["options"][0]["weighted_score_interval"]==["19/25","19/25"]
    d["weights"]={"cost":"1/5","accuracy":"4/5"}
    assert analyze(d)["selected_option"]=="B"

def test_tie_no_unique_choice():
    d=example();d["weights"]={"cost":"1/2","accuracy":"1/2"}
    r=analyze(d)
    assert r["selected_option"] is None and r["status"]=="weighted_choice_unresolved"

def test_uncertain_option_blocks_choice():
    d=example();d["weights"]={"cost":"1/5","accuracy":"4/5"}
    d["options"][3]["values"]={"cost":["0","80"],"accuracy":["95","100"]}
    r=analyze(d)
    assert r["uncertain"]==["D"] and r["selected_option"] is None

def test_robust_dominance_not_midpoint_dominance():
    d=example();d["options"]=d["options"][:2]
    d["options"][0]["values"]={"cost":["10","40"],"accuracy":["60","90"]}
    d["options"][1]["values"]={"cost":["30","50"],"accuracy":["55","75"]}
    r=analyze(d)
    assert r["midpoint_pareto"]["nondominated"]==["A"]
    assert r["robust_pareto"]["nondominated"]==["A","B"]

def test_constraint_boundaries_and_no_admissible():
    d=example();d["options"]=d["options"][:2]
    d["options"][0]["values"]={"cost":["70","70"],"accuracy":["50","50"]}
    d["options"][1]["values"]={"cost":["70","71"],"accuracy":["49","50"]}
    assert analyze(d)["admissible"]==["A"]
    d["options"][0]["values"]["accuracy"]=["49","49"]
    r=analyze(d)
    assert r["status"]=="no_certified_admissible_option" and r["uncertain"]==["B"]

def test_permutation_invariance():
    d=example();d["weights"]={"cost":"1/5","accuracy":"4/5"}
    r=analyze(d);d["criteria"].reverse();d["options"].reverse()
    other=analyze(d)
    for k in ("status","admissible","excluded","options","midpoint_pareto","robust_pareto","selected_option"):
        assert r[k]==other[k]

@pytest.mark.parametrize("case",["duplicate","missing_value","bad_interval","outside_scale","zero_scale","negative_weight","weight_sum","bad_constraint","bad_sense","missing"])
def test_validation(case):
    d=example()
    if case=="duplicate":d["options"][1]["id"]="A"
    elif case=="missing_value":del d["options"][0]["values"]["cost"]
    elif case=="bad_interval":d["options"][0]["values"]["cost"]=["2","1"]
    elif case=="outside_scale":d["options"][0]["values"]["cost"]=["0","101"]
    elif case=="zero_scale":d["criteria"][0]["scale"]=["1","1"]
    elif case=="negative_weight":d["weights"]={"cost":"-1","accuracy":"2"}
    elif case=="weight_sum":d["weights"]={"cost":"1","accuracy":"1"}
    elif case=="bad_constraint":d["criteria"][0]["constraint"]["relation"]="eq"
    elif case=="bad_sense":d["criteria"][0]["sense"]="unknown"
    else:del d["weights"]
    with pytest.raises(ValueError):analyze(d)

def test_replay_integrity():
    r=analyze(example());r["selected_option"]="C"
    with pytest.raises(ValueError,match="checksum"):reproduce(r)

def test_maximum_comparison_budget():
    d=example()
    d["options"]=[{"id":f"o{i}","values":{"cost":[str(i),str(i)],"accuracy":["80","80"]}} for i in range(32)]
    d["weights"]={"cost":"1","accuracy":"0"}
    r=analyze(d)
    assert r["selected_option"]=="o0"
    assert len(r["robust_pareto"]["dominance_witnesses"])==496
    assert not r["physical_validation"] and not r["independently_validated"]
