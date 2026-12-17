import pytest
from super_professeur.prometheus_research_foundation import search_publications,normalize_publications,compare_evidence,research_plan

def pub(doi="10.1234/example"):
    return {"DOI":doi,"title":["Synthetic test publication"],"issued":{"date-parts":[[2020]]},"license":[{"URL":"https://example.org/license"}]}

def claim(doi,stance):
    return {"doi":doi,"stance":stance,"excerpt":"Synthetic finding"}

def test_permission():
    with pytest.raises(PermissionError):
        search_publications("physics")

def test_normalize():
    rows=normalize_publications([pub(),pub("10.1234/EXAMPLE"),pub("invalid")])
    assert len(rows)==1 and rows[0]["year"]==2020
    assert not rows[0]["training_rights_verified"]
    assert not rows[0]["fulltext_acquired"]

def test_conflicting_evidence():
    result=compare_evidence([claim("10.1234/a","supports"),claim("10.1234/b","contradicts")])
    assert result["conflict_detected"]
    assert not result["claim_verified"]

def test_duplicate_evidence():
    with pytest.raises(ValueError):
        compare_evidence([claim("10.1234/a","supports"),claim("10.1234/A","contradicts")])

def test_research_plan():
    pubs=normalize_publications([pub("10.1234/a"),pub("10.1234/b")])
    claims=[claim("10.1234/a","supports"),claim("10.1234/b","contradicts")]
    result=research_plan("What is the effect?",pubs,claims)
    assert result["status"]=="draft_research_plan"
    assert "conflicting_findings_require_review" in result["review_gaps"]
    assert not result["training_authorized"]
    assert result==research_plan("What is the effect?",pubs,claims)

def test_unknown_source():
    with pytest.raises(ValueError,match="outside"):
        research_plan("question",normalize_publications([pub()]),[claim("10.1234/other","supports")])

def test_empty_collection():
    result=research_plan("question",[])
    assert "no_publications_supplied" in result["review_gaps"]
    assert not result["scientific_novelty_verified"]
