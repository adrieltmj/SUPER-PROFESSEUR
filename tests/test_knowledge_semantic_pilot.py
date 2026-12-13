import pytest
from super_professeur.knowledge import SEEDS
from super_professeur.knowledge_semantic_pilot import CASES,NEGATIVES,stable_rank,fuse,choose_hybrid

def test_new_cases_are_valid():
    docs={d.id:d for d in SEEDS}
    assert len(CASES)==27 and len(NEGATIVES)==8
    assert len({docs[i].domain for i,_ in CASES})==27
    assert len({q for _,q in CASES})==27

def test_stable_rank_and_fusion():
    assert stable_rank({"b":0.7,"a":0.7})==["a","b"]
    assert fuse(["a","b"],["b","a"])==["a","b"]
    with pytest.raises(ValueError):stable_rank({"a":float("nan")})
    with pytest.raises(ValueError):fuse(["a","a"],["a"])

def test_abstention_and_bounds():
    assert choose_hybrid([],{"a":.83,"b":.82})==[]
    assert choose_hybrid([],{"a":.81,"b":.7})==[]
    assert choose_hybrid([],{"a":.9,"b":.8})==["a"]
    assert choose_hybrid(["a"],{"a":.8,"b":.7})[0]=="a"
    with pytest.raises(ValueError):choose_hybrid(["missing"],{"a":.8})
