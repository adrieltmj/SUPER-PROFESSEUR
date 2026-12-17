import json
import pytest
from super_professeur import scientific_knowledge as k
from super_professeur.scientific_tool_registry import execute

def test_openalex(monkeypatch):
    monkeypatch.setenv("OPENALEX_API_KEY","test-only")
    monkeypatch.setattr(k,"_fetch",lambda url:json.dumps({"results":[{"id":"W1","display_name":"Example","referenced_works":["W2"]}]}).encode())
    r=execute("prometheus.openalex",{"query":"physics"},allow_network=True)["result"]
    assert r[0]["references"]==["W2"]
    assert r[0]["review_status"]=="unverified"

def test_arxiv(monkeypatch):
    monkeypatch.setattr(k,"_fetch",lambda url:b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>example</id><title>Test paper</title><published>2025-01-01</published></entry></feed>')
    r=execute("prometheus.arxiv",{"query":"math"},allow_network=True)["result"]
    assert r[0]["review_status"]=="unverified_preprint"

@pytest.mark.parametrize("tool",["prometheus.openalex","prometheus.arxiv"])
def test_permission(tool):
    with pytest.raises(PermissionError):
        execute(tool,{"query":"physics"})

def test_xml_rejection():
    with pytest.raises(ValueError):
        k.parse_arxiv(b'<!DOCTYPE feed [<!ENTITY x "test">]><feed/>')

def test_map():
    r=execute("prometheus.map",{"records":[{"id":"a","references":["b","c"]},{"id":"b"}]})["result"]
    assert r["internal_edges"]==[["a","b"]]
    assert r["external_reference_count"]==1
    assert not r["claims_validated"]

def test_quarantine():
    r=execute("athena.stage",{"record":{"source":"arxiv","id":"a"},"claim":"candidate","evidence":"declared evidence","rights_reference":"declared license"})["result"]
    assert r["status"]=="quarantined_pending_review"
    assert not r["training_authorized"] and not r["rights_verified"] and not r["claim_verified"]
    assert len(r["sha256"])==64

def test_missing_key(monkeypatch):
    monkeypatch.delenv("OPENALEX_API_KEY",raising=False)
    with pytest.raises(RuntimeError,match="OPENALEX_API_KEY"):
        k.search_openalex("physics",allow_network=True)
