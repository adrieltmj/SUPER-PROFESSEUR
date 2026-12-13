import pytest
from super_professeur.genesis_analogy import explore,reproduce,MAX_MAPPINGS

def poly(*terms):
    return [{"powers":list(p),"coefficient":str(c)} for p,c in terms]

def example():
    return {"source":{"discipline":"thermal relaxation (normalized)","domain":[["0","1"]],"initial":["1/2"],"field":[poly(((1,),-2))]},
            "target":{"discipline":"electrical relaxation (normalized)","domain":[["0","3"]],"initial":["3/2"],"field":[poly(((1,),-1))]},
            "coordinate_scales":["1","2","3"],"time_scales":["1","2"]}

def test_exact_relaxation_analogy():
    r=explore(example())
    assert r["status"]=="compatible_structural_mapping"
    assert r["search"]["examined_mappings"]==6
    assert r["search"]["field_identity_count"]==3
    assert r["search"]["context_compatible_count"]==1
    assert r["selected_mapping"]["coordinate_scales"]==["3"]
    assert r["selected_mapping"]["time_scale"]=="2"
    assert r["selected_mapping"]["forward_coefficient_check"]
    assert not r["physical_equivalence_verified"] and reproduce(r)["matches"]

def test_signed_permutation_oscillator():
    d={"source":{"discipline":"mechanical","domain":[["-1","1"],["-2","2"]],"initial":["1","0"],
                 "field":[poly(((0,1),1)),poly(((1,0),-1))]},
       "target":{"discipline":"normalized electrical oscillator","domain":[["-4","4"],["-1","1"]],"initial":["0","-1"],
                 "field":[poly(((0,1),2)),poly(((1,0),"-1/2"))]},
       "coordinate_scales":["-1","1","2"],"time_scales":["1"]}
    r=explore(d)
    assert r["status"]=="compatible_structural_mapping"
    m=r["selected_mapping"]
    assert m["target_coordinate_source_indices"]==[1,0]
    assert m["coordinate_scales"]==["2","-1"]
    assert m["domain_matches"] and m["initial_matches"]

def test_nonlinear_logistic_scaling():
    d=example()
    d["source"]["field"]=[poly(((1,),2),((2,),-2))]
    d["target"]["field"]=[poly(((1,),1),((2,),"-1/3"))]
    r=explore(d)
    assert r["selected_mapping"]["coordinate_scales"]==["3"]
    assert r["selected_mapping"]["time_scale"]=="2"

def test_exact_field_but_incompatible_context():
    d=example();d["target"]["initial"]=["1"]
    r=explore(d)
    assert r["status"]=="field_identity_without_matching_context"
    assert r["mathematical_field_equivalence_found"] and r["selected_mapping"] is None

def test_no_mapping_is_not_general_impossibility():
    d=example();d["target"]["field"]=[poly(((2,),-1))]
    r=explore(d)
    assert r["status"]=="no_mapping_in_declared_family"
    assert not r["mathematical_field_equivalence_found"]

def test_full_budget_and_nonunique_mapping():
    s={"discipline":"normalized zero field","domain":[["0","0"]]*4,"initial":["0"]*4,
       "field":[poly(((0,0,0,0),0)) for _ in range(4)]}
    r=explore({"source":s,"target":s,"coordinate_scales":["-1","1","2"],"time_scales":["1","2","3"]})
    assert r["search"]["examined_mappings"]==MAX_MAPPINGS
    assert r["search"]["context_compatible_count"]==MAX_MAPPINGS
    assert len(r["context_compatible_examples"])==8 and not r["unique_context_mapping"]

@pytest.mark.parametrize("case",["zero_scale","negative_time","duplicate","too_many","dimension","bad_degree","outside","reverse","label"])
def test_input_validation(case):
    d=example()
    if case=="zero_scale":d["coordinate_scales"]=["0"]
    elif case=="negative_time":d["time_scales"]=["-1"]
    elif case=="duplicate":d["coordinate_scales"]=["1","2/2"]
    elif case=="too_many":d["coordinate_scales"]=["1","2","3","4"]
    elif case=="dimension":d["target"]["domain"].append(["0","1"])
    elif case=="bad_degree":d["target"]["field"]=[poly(((4,),1))]
    elif case=="outside":d["target"]["initial"]=["4"]
    elif case=="reverse":d["source"]["domain"]=[["1","0"]]
    else:d["source"]["discipline"]=" "
    with pytest.raises(ValueError):explore(d)

def test_order_invariant_search_and_tamper():
    d=example();a=explore(d);d["coordinate_scales"].reverse();d["time_scales"].reverse()
    b=explore(d)
    assert a["selected_mapping"]==b["selected_mapping"] and a["search"]==b["search"]
    a["selected_mapping"]["time_scale"]="99"
    with pytest.raises(ValueError,match="checksum"):reproduce(a)
