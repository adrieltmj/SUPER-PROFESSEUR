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


def test_canonical_expression_preserves_tree():
    from super_professeur.sapiens_structural_search import canonical_expression
    assert canonical_expression("(N1*N2)-N3")=="N1*N2-N3"
    assert canonical_expression("(N1-N2)*N3")=="(N1-N2)*N3"
    assert canonical_expression("N1/(N2*N3)")=="N1/(N2*N3)"
    for expression in candidates("8, 3, 4, 5"):
        normalized=canonical_expression(expression)
        original=inspect(expression,"8, 3, 4, 5")
        updated=inspect(normalized,"8, 3, 4, 5")
        assert original["fingerprint"]==updated["fingerprint"]
        assert original["answer"]==updated["answer"]

def test_calibrated_scores_remove_prior_bias():
    from super_professeur.sapiens_structural_search import contrast_scores
    question="An arbitrary question"
    options=("N1+N2","N1*N2")
    calls=[]
    def scorer(q,o,*,neutral):
        assert q==question and o==options
        calls.append(neutral)
        return [-0.2,-1.0] if neutral else [-0.3,-0.5]
    result=contrast_scores(question,options,scorer)
    assert result[1]>result[0]
    assert calls==[False,True]
    with pytest.raises(ValueError):contrast_scores(question,options,scorer,prior_weight=2)
    with pytest.raises(ValueError):contrast_scores(question,options,lambda q,o,**kw:[0])

def test_calibrated_rank_still_abstains():
    from super_professeur.sapiens_structural_search import calibrated_candidates
    question="Start with 8 items, remove 3, multiply by 4"
    options=calibrated_candidates(question)
    assert "N1*N2-N3" in options and "(N1-N2)*N3" in options
    assert rank(question,lambda q,o:[0.0]*len(o),canonical=True)["status"]=="ambiguous_ranking"
    r=rank(question,lambda q,o:[float(e=="(N1-N2)*N3") for e in o],canonical=True)
    assert r["answer"]=="20" and not r["semantic_verified"]
