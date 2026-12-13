from dataclasses import replace
import pytest
from super_professeur.knowledge import SEEDS
from super_professeur.knowledge_retrieval_v2 import units,rank_documents
from super_professeur.knowledge_retrieval_v2_benchmark import run

def test_phrase_aliases_do_not_match_unrelated_words():
    assert units("BFS")==units("parcours en largeur")
    assert "alias:bfs" not in units("largeur")
    assert "alias:dfs" not in units("profondeur")
    assert units("DNA")==units("ADN")
    assert not units("Explique cette notion.")
    assert not units("Qu'est-ce que cela signifie ?")

def test_rejected_revision_cannot_resurrect():
    doc=next(d for d in SEEDS if d.id=="bio-dna")
    rejected=replace(doc,status="rejected",revision=2)
    assert rank_documents([doc,rejected],"ADN")==[]
    assert rank_documents([rejected,doc],"ADN")==[]
    with pytest.raises(ValueError,match="Conflicting"):
        rank_documents([doc,replace(doc,body="Different content")],"ADN")

def test_domain_and_bounds():
    assert rank_documents(SEEDS,"DNA","biologie")[0]["document"]["id"]=="bio-dna"
    assert rank_documents(SEEDS,"DNA","physique")==[]
    assert rank_documents(SEEDS,"Explique cette notion.")==[]
    assert rank_documents(SEEDS,"Qu'est-ce que le traxulon ?")==[]
    with pytest.raises(ValueError):rank_documents(SEEDS,"x"*301)

def test_comparative_report():
    report=run()
    assert report["cross_domain"]["positive_cases"]==27
    assert report["cross_domain"]["negative_cases"]==8
    assert all(r["domain"] is None for r in report["cross_domain"]["records"])
    from super_professeur.knowledge_retrieval_benchmark import run as run_v1
    reference=run_v1()["candidate"]
    assert report["historical"]["scores"]["v1"]["top1"]==reference["top1"]
    assert reference["top1"]>=25
    assert reference["top3"]==27
    assert report["historical"]["scores"]["v1"]["abstentions"]==4
    assert not report["automatic_promotion"]


def test_tied_scores_use_document_id_not_input_order():
    from super_professeur.knowledge_retrieval_candidate import rank_documents as v1
    doc=next(d for d in SEEDS if d.id=="bio-dna")
    other=replace(doc,id="aaa-dna")
    for rank in (v1,rank_documents):
        forward=rank([doc,other],"ADN")
        backward=rank([other,doc],"ADN")
        assert forward==backward
        assert [r["document"]["id"] for r in forward]==["aaa-dna","bio-dna"]
