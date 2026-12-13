import pytest
from super_professeur.sapiens_structural_search import candidates,rank,MAX_CANDIDATES
from super_professeur.sapiens_indexed import inspect

def test_bounded_enumeration():
    assert len(candidates("2, 3, 4, 5"))==320
    assert MAX_CANDIDATES>=320
    assert candidates("2, 3, 4, 5, 6")==[]
    assert candidates("Only 2")==[]
    assert "N1/ N2" not in candidates("2 and 0")
    assert "N1/N2" not in candidates("2 and 0")

def test_order_coverage():
    options=candidates("Start with 8 items, remove 3, multiply by 4")
    assert "(N1-N2)*N3" in options
    assert "(N1*N2)-N3" in options
    assert "N1-(N2*N3)" in options

def test_rank_does_not_receive_target():
    question="Start with 8 items, remove 3, multiply by 4"
    def scorer(q,options):
        assert q==question
        return [float(s=="(N1-N2)*N3") for s in options]
    result=rank(question,scorer)
    assert result["answer"]=="20"
    assert result["arithmetic_checked"]
    assert not result["semantic_verified"]
    assert not result["eligible_for_teaching_as_fact"]

def test_ties_abstain():
    assert rank("2 and 3",lambda q,o:[0.0]*len(o))["status"]=="ambiguous_ranking"
    with pytest.raises(ValueError):rank("2 and 3",lambda q,o:[float("nan")]*len(o))
    with pytest.raises(ValueError):rank("2 and 3",lambda q,o:[])
    assert rank("no numbers",lambda q,o:pytest.fail("Unexpected scoring"))["status"]=="unsupported_search_scope"

def test_percentage_grammar():
    assert "N1-N1*N2/100" in candidates("A price of 80 with a 25% discount")
    assert "N1-N1*N2/100" not in candidates("80 and 25")

def test_development_coverage():
    from super_professeur.sapiens_adaptive_training import corpus
    _,sets=corpus()
    for rows in sets.values():
        for row in rows:
            expected=inspect(row["chosen"],row["question"])["fingerprint"]
            assert any(inspect(s,row["question"])["fingerprint"]==expected
                       for s in candidates(row["question"]))
