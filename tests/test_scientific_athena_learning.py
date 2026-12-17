import pytest
from super_professeur.scientific_tool_registry import execute

def run(name,**args):
    return execute("athena."+name,args)["result"]

def test_classification():
    r=run("classify",text="Quantum physics and énergie")
    assert r["domains"][0]=="physics"
    assert not r["classification_verified"]

def test_unknown_domain():
    assert run("classify",text="bonjour")["domains"]==["unclassified"]

def test_deduplication():
    r=run("deduplicate",records=[{"id":"a","claim":"Quantum physics!"},{"id":"b","claim":"quantum physics"}])
    assert r["exact_normalized_duplicates"]==1
    assert not r["semantic_equivalence_verified"]

def test_evidence():
    e={"source_id":"paper","method":"experiment","sample_description":"sample","limitations":"bias","reproduction_reference":None}
    r=run("evidence",evidence=e)
    assert r["missing_fields"]==["reproduction_reference"]
    assert not r["metadata_complete"]
    assert not r["evidence_quality_verified"]

def test_learning_path():
    r=run("path",topics=[{"id":"advanced","prerequisites":["basic"]},{"id":"basic","prerequisites":[]}])
    assert r["ordered_topics"]==["basic","advanced"]

def test_cycle():
    with pytest.raises(ValueError,match="cyclic"):
        run("path",topics=[{"id":"a","prerequisites":["b"]},{"id":"b","prerequisites":["a"]}])

def test_unknown_prerequisite():
    with pytest.raises(ValueError,match="unknown"):
        run("path",topics=[{"id":"a","prerequisites":["b"]}])

def test_manifest():
    rows=[{"id":"a","claim":"candidate","source_id":"paper","rights_reference":"declared rights"},{"id":"b","claim":"another","source_id":"paper","rights_reference":"declared rights"}]
    r=run("consolidate",candidates=rows)
    assert r["manifest_sha256"]==run("consolidate",candidates=rows[::-1])["manifest_sha256"]
    assert r["count"]==2
    assert not r["training_authorized"] and not r["claims_verified"] and not r["rights_verified"]

def test_duplicate_identifier():
    with pytest.raises(ValueError,match="duplicate"):
        run("deduplicate",records=[{"id":"a","claim":"one"},{"id":"a","claim":"two"}])
