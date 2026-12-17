import pytest
from super_professeur.logos_diagnostic import diagnose, suite
from super_professeur.athena_corrective_learning import corrective_candidates
from super_professeur.athena_frontier_corpus import normalize

def test_corrective_generation():
    report=diagnose(lambda prompt:"incorrect",count=12)
    result=corrective_candidates(report,new_seed=91,reviewer="test fixture")
    assert result["status"]=="quarantined_pending_review"
    assert not result["training_authorized"]
    assert result["independent_evaluation_required"]
    rows=result["corpus"]["partitions"]["train"]
    assert rows
    heldout={normalize(r[3]) for r in suite(report["seed"],12)}
    assert not heldout.intersection(normalize(r["prompt"]) for r in rows)
    assert len(rows)==len({normalize(r["prompt"]) for r in rows})
    assert all(r["split"]=="train" for r in rows)

def test_empty_is_not_knowledge_failure():
    report=diagnose(lambda prompt:"",count=1)
    result=corrective_candidates(report,new_seed=91,reviewer="test fixture")
    assert result["error_counts"]==[]
    assert result["corpus"]["manifest"]["train"]["count"]==0

def test_report_identity():
    report=diagnose(lambda prompt:"wrong",count=1)
    report["rows"][0]["prompt_sha256"]="0"*64
    with pytest.raises(ValueError,match="identity mismatch"):
        corrective_candidates(report,new_seed=91,reviewer="test fixture")

def test_same_seed_rejected():
    report=diagnose(lambda prompt:"wrong",count=1)
    with pytest.raises(ValueError,match="distinct"):
        corrective_candidates(report,new_seed=report["seed"],reviewer="test fixture")

def test_duplicate_report_row_rejected():
    report=diagnose(lambda prompt:"wrong",count=1)
    report["rows"].append(report["rows"][0])
    with pytest.raises(ValueError,match="repeated"):
        corrective_candidates(report,new_seed=91,reviewer="test fixture")
