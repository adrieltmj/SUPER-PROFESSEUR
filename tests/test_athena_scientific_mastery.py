import hashlib
import pytest
from super_professeur.athena_scientific_mastery import Knowledge,Relation,build_index,verify_source,lesson_plan

def node(ident,discipline="mathematics",difficulty=1,status="supported"):
    return Knowledge(ident,discipline,ident,"claim "+ident,"fixture",
        hashlib.sha256(b"fixture").hexdigest(),difficulty,"original",status)

def test_prerequisites():
    idx=build_index([node("algebra"),node("mechanics","physics",3)],
        [Relation("algebra","mechanics","prerequisite")])
    plan=lesson_plan(idx,"mechanics")
    assert [r["ident"] for r in plan["steps"]]==["algebra","mechanics"]
    assert plan["steps"][1]["activity"]=="guided_foundations"
    assert all(not r["teaching_as_fact_authorized"] for r in plan["steps"])

def test_mastered():
    idx=build_index([node("a"),node("b")],[Relation("a","b","prerequisite")])
    assert [r["ident"] for r in lesson_plan(idx,"b",mastered=["a"])["steps"]]==["b"]

def test_cycle():
    with pytest.raises(ValueError,match="cyclic"):
        build_index([node("a"),node("b")],[Relation("a","b","prerequisite"),Relation("b","a","prerequisite")])

def test_conflict():
    idx=build_index([node("a"),node("b")],[Relation("a","b","contradicts")])
    assert lesson_plan(idx,"a")["steps"][0]["activity"]=="review_conflict"

def test_source():
    assert verify_source(node("a"),b"fixture")["integrity_matches"]
    assert not verify_source(node("a"),b"wrong")["integrity_matches"]
    assert not verify_source(node("a"),b"fixture")["claim_verified"]

def test_duplicate():
    with pytest.raises(ValueError,match="duplicate"):
        build_index([node("a"),node("a")])

def test_rejected():
    idx=build_index([node("a",status="rejected")])
    assert lesson_plan(idx,"a")["steps"][0]["activity"]=="review_conflict"
