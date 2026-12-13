import pytest
from super_professeur.logos_teacher import pack_curriculum,verified_examples
from super_professeur.logos_continuum import Continuum,snapshot

def answers():
    return {r["id"]:r["expected"] for r in verified_examples(pack_curriculum()["validation"],"validation")}

def baseline():
    result=answers()
    result[next(iter(result))]="wrong"
    return result

def test_persistent_cycle_and_review(tmp_path):
    path=tmp_path/"cycles.sqlite"
    journal=Continuum(path)
    p=journal.propose("a"*64,baseline(),32)
    assert len(p["selected"])==32
    assert all(r["split"]=="train" for r in p["selected"])
    with pytest.raises(ValueError,match="pending"):
        journal.propose("a"*64,baseline(),16)
    reopened=Continuum(path)
    report=reopened.review(p["cycle_id"],"b"*64,answers())
    assert report["before_correct"]==47
    assert report["after_correct"]==48
    assert report["eligible_for_independent_review"]
    assert not report["automatic_promotion"]
    assert reopened.history()[0]["report"]==report
    with pytest.raises(ValueError):
        reopened.review(p["cycle_id"],"c"*64,answers())

def test_regression_blocks_review_eligibility(tmp_path):
    journal=Continuum(tmp_path/"cycles.sqlite")
    p=journal.propose("a"*64,baseline())
    after=answers()
    after[list(after)[1]]="wrong"
    report=journal.review(p["cycle_id"],"b"*64,after)
    assert len(report["gains"])==len(report["regressions"])==1
    assert not report["eligible_for_independent_review"]

def test_complete_probe_and_distinct_candidate_required(tmp_path):
    journal=Continuum(tmp_path/"cycles.sqlite")
    with pytest.raises(ValueError):
        snapshot({})
    with pytest.raises(ValueError):
        journal.propose("a"*64,answers())
    p=journal.propose("a"*64,baseline())
    with pytest.raises(ValueError):
        journal.review(p["cycle_id"],"a"*64,answers())
    journal.abandon(p["cycle_id"])
    assert journal.history()[0]["status"]=="abandoned"
    with pytest.raises(ValueError,match="Identical"):
        journal.propose("a"*64,baseline())

def test_cumulative_budget_includes_abandoned_cycles(tmp_path):
    journal=Continuum(tmp_path/"cycles.sqlite")
    for model in ("a","b"):
        p=journal.propose(model*64,baseline(),192)
        journal.abandon(p["cycle_id"])
    with pytest.raises(ValueError,match="budget"):
        journal.propose("c"*64,baseline(),8)

def test_no_gain_no_eligibility(tmp_path):
    journal=Continuum(tmp_path/"cycles.sqlite")
    p=journal.propose("a"*64,baseline())
    assert not journal.review(p["cycle_id"],"b"*64,baseline())["eligible_for_independent_review"]
