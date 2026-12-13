from dataclasses import replace
import pytest
from super_professeur.knowledge import SEEDS
from super_professeur.knowledge_retrieval_candidate import units,rank_documents
from super_professeur.knowledge_retrieval_benchmark import run

def test_alias_and_filler():
    assert units("Explique le DNA") & units("ADN")
    assert not units("Pourquoi ?")
    assert "alias:adn" not in units("adnologie")

def test_status_domain_and_revision():
    doc=next(d for d in SEEDS if d.id=="bio-dna")
    rejected=replace(doc,status="rejected",revision=2)
    assert rank_documents([rejected],"ADN")==[]
    assert rank_documents([doc],"ADN","physique")==[]
    result=rank_documents([doc],"DNA","biologie")[0]
    assert result["document"]["sha256"]==doc.digest
    assert not result["independently_validated"]

def test_bounds_and_determinism():
    with pytest.raises(ValueError):rank_documents(SEEDS,"ADN",limit=21)
    with pytest.raises(ValueError):rank_documents(SEEDS,"x"*301)
    assert rank_documents(SEEDS,"xylobrafion")==[]
    assert rank_documents(SEEDS,"dilatation du temps")==rank_documents(reversed(SEEDS),"dilatation du temps")

def test_diagnostic_report():
    report=run()
    assert report["positive_cases"]==27 and report["negative_cases"]==6
    assert len({r["domain"] for r in report["records"]})==27
    assert not report["automatic_promotion"] and not report["training_performed"]
    for name in ("baseline","candidate"):
        assert 0<=report[name]["top1"]<=report[name]["top3"]<=27
        assert 0<=report[name]["negative_abstentions"]<=6
