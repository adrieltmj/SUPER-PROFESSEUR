from dataclasses import replace
import pytest
from super_professeur.knowledge import SEEDS
from super_professeur.knowledge_consistency import EXAMPLES
from super_professeur.knowledge_synthesis import synthesize

def test_documented_multihop_synthesis():
    selected=["math-derivative","ai-gradient-descent"]
    r=synthesize(SEEDS,selected)
    assert r["status"]=="documented_outline"
    assert [s["citation"]["id"] for s in r["sections"]]==selected
    assert r["connections"][0]["path"]==["math-derivative","math-gradient","ai-gradient-descent"]
    refs={d["id"]:d for d in r["references"]}
    assert set(refs)==set(selected)|{"math-gradient"}
    for section in r["sections"]:
        doc=refs[section["citation"]["id"]]
        assert section["text"]==doc["body"]
        assert section["citation"]["sha256"]==doc["sha256"]
    for step in r["connections"][0]["steps"]:
        assert step["limitation"] and len(step["citations"])==2
        assert all(c["sha256"]==refs[c["id"]]["sha256"] for c in step["citations"])
    assert not r["scientific_inference_verified"] and not r["automatic_discovery"]
    assert synthesize(reversed(SEEDS),selected)==r

def test_unrelated_topics_do_not_invent_links():
    r=synthesize(SEEDS,["econ-demand","ling-morphology"])
    assert r["status"]=="partial_documentation"
    assert not r["connections"]
    assert len(r["unresolved_connections"])==1
    assert len(r["sections"])==2

def test_conflict_is_not_silently_resolved():
    ident,source,claim=EXAMPLES[0]
    r=synthesize(SEEDS,[source],[(ident,replace(claim,low="3",high="3"))])
    assert r["status"]=="conflict_requires_review"
    assert r["numerical_checks"][0]["status"]=="structured_conflict"
    assert r["numerical_checks"][0]["citation"]["id"]==source
    assert not r["scientific_inference_verified"]

def test_equivalent_numerical_check():
    ident,source,claim=EXAMPLES[0]
    r=synthesize(SEEDS,[source],[(ident,claim)])
    assert r["status"]=="documented_outline"
    assert r["numerical_checks"][0]["status"]=="equivalent"

def test_updated_reference_disables_bridge():
    old=next(d for d in SEEDS if d.id=="math-gradient")
    updated=replace(old,revision=2,body=old.body+" Nouvelle version.")
    r=synthesize([*SEEDS,updated],["math-derivative","ai-gradient-descent"])
    assert r["status"]=="partial_documentation"
    assert "math-gradient" not in {d["id"] for d in r["references"]}
    with pytest.raises(LookupError):
        synthesize([*SEEDS,replace(old,revision=2,status="rejected")],["math-gradient"])

@pytest.mark.parametrize("ids",[[],["math-gradient"]*2,["math-gradient"]*5,"math-gradient",[None]])
def test_bounds(ids):
    with pytest.raises(ValueError):synthesize(SEEDS,ids)

def test_check_budget():
    ident,source,claim=EXAMPLES[0]
    with pytest.raises(ValueError):synthesize(SEEDS,[source],[(ident,claim)]*4)
    with pytest.raises(ValueError):synthesize(SEEDS,[source],[(ident,"unstructured")])
