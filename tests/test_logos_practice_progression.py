import pytest
from fastapi.testclient import TestClient
from super_professeur.logos_practice_progression import recommend
from super_professeur.logos_omega_teaching_api import create_app, _bank


def sample(level=2):
    return {str(i): {"topic":"mean", "language":"en", "level":level, "parameters":[i, i+2]} for i in range(1,4)}


def attempts(answers, assisted=(False,False,False)):
    return [{"lesson_id":str(i+1),"answer":a,"assisted":assisted[i]} for i,a in enumerate(answers)]


@pytest.mark.parametrize("level,answers,expected,reason", [
    (2,["2","3","4"],3,"challenge"),
    (3,["2","3","4"],3,"maintain"),
    (2,["99","98","4"],1,"consolidate"),
    (1,["99","98","4"],1,"maintain"),
    (2,["2","3","99"],2,"maintain"),
    (2,["2","3"],2,"insufficient_evidence"),
    (2,["2","invalid","4"],2,"insufficient_evidence"),
])
def test_progression(level,answers,expected,reason):
    r=recommend(attempts(answers),sample(level))
    assert r["recommended_level"]==expected and r["reason"]==reason
    assert not r["mastery_certified"] and not r["training_performed"]
    assert not r["first_attempt_independently_verified"]


def test_assisted_answer_not_used():
    r=recommend(attempts(["2","3","4"],(True,False,False)),sample())
    assert r["reason"]=="insufficient_evidence" and r["observations"]["assisted"]==1
    assert r["observations"]["correct"]==2


def test_duplicate_and_mixed_rejected():
    rows=attempts(["2","3","4"])
    with pytest.raises(ValueError):
        recommend([rows[0],rows[0]],sample())
    bank=sample()
    bank["2"]["level"]=1
    with pytest.raises(ValueError):
        recommend(rows,bank)
    with pytest.raises(ValueError):
        recommend([{"lesson_id":"unknown","answer":"2","assisted":False}],sample())


def test_api_recomputes_without_returning_targets():
    bank=_bank()
    rows=[r for r in bank.values() if r["topic"]=="mean" and r["language"]=="en" and r["level"]==2][:3]
    submitted=[{"lesson_id":r["id"],"answer":r["expected"],"assisted":False} for r in rows]
    c=TestClient(create_app())
    response=c.post("/practice/recommendation",json={"attempts":submitted})
    assert response.status_code==200
    r=response.json()
    assert r["recommended_level"]==3 and r["observations"]["correct"]==3
    assert "answer" not in r and "expected" not in r and not r["external_validation"]
    assert c.post("/practice/recommendation",json={"attempts":[submitted[0]]*3}).status_code==422
    assert c.post("/practice/recommendation",json={"attempts":[dict(submitted[0],correct=True)]}).status_code==422


def test_review_focus_counts_only_unassisted_specific_patterns():
    r = recommend(attempts(["4","6","8"], (False, False, True)), sample())
    assert r["observations"] == {"correct":0,"wrong":2,"assisted":1,"invalid":0}
    assert r["review_focus"] == [{"kind":"sum_only","hint":"Check whether you divided the sum by the number of values.","matches":2}]
    assert r["reasoning_inferred"] is False
    assert r["reason"] == "insufficient_evidence"


def test_no_claim_for_unknown_or_invalid_answers():
    r = recommend(attempts(["99","bad","4"]), sample())
    assert r["review_focus"] == [] and not r["reasoning_inferred"]
    assert r["observations"]["invalid"] == 1


def test_single_answer_focus_without_level_change():
    r = recommend(attempts(["4"]), sample())
    assert r["recommended_level"] == 2 and r["reason"] == "insufficient_evidence"
    assert r["review_focus"][0]["matches"] == 1


def test_ambiguous_patterns_are_not_diagnosed():
    bank = {"1":{"topic":"linear_equation","language":"fr","level":2,"parameters":[2,1,3]}}
    r = recommend(attempts(["2"]), bank)
    assert r["observations"]["wrong"] == 1
    assert r["review_focus"] == []


@pytest.mark.parametrize("answers,assisted,basis,offsets", [
    (["2","3","4"],(False,False,False),"three_correct",[3,7,14]),
    (["2","3","99"],(False,False,False),"observed_error",[1,3,7]),
    (["2","3","4"],(True,False,False),"limited_evidence",[1,3,7]),
    (["2","invalid","4"],(False,False,False),"limited_evidence",[1,3,7]),
    (["2"],(False,False,False),"limited_evidence",[1,3,7]),
])
def test_review_schedule_conservative_and_not_retention_claim(answers,assisted,basis,offsets):
    r=recommend(attempts(answers,assisted),sample())
    plan=r["review_plan"]
    assert plan=={"basis":basis,"day_offsets":offsets,"level":2,"examples_per_review":3,
                  "prefer_unseen_problems":True,"retention_measured":False,"reminders_scheduled":False}
    assert r["mastery_certified"] is False


def test_review_schedule_rechecks_original_level_not_promoted_level():
    r=recommend(attempts(["2","3","4"]),sample())
    assert r["recommended_level"]==3
    assert r["review_plan"]["level"]==2


def comparison_sample():
    bank={}
    for i in range(1,7):
        bank[str(i)]={"topic":"mean","language":"en","level":2,
                     "parameters":[i,i+2],"canonical_problem_id":str(i)}
    def batch(start, values, assisted=False):
        return [{"lesson_id":str(start+j),"answer":v,"assisted":assisted and j==0} for j,v in enumerate(values)]
    return bank,batch


@pytest.mark.parametrize("before,after,delta", [
    (["2","99","99"],["5","6","7"],2),
    (["2","3","4"],["99","99","99"],-3),
    (["2","3","99"],["5","6","99"],0),
])
def test_autonomy_comparison_descriptive(before,after,delta):
    from super_professeur.logos_practice_progression import compare_autonomy
    bank,batch=comparison_sample()
    result=compare_autonomy(batch(1,before),batch(4,after),bank)
    assert result["comparable"] and result["change_correct"]==delta
    assert not result["mastery_certified"] and not result["retention_measured"]
    assert not result["causal_improvement_established"]


def test_autonomy_assisted_or_invalid_is_not_comparable():
    from super_professeur.logos_practice_progression import compare_autonomy
    bank,batch=comparison_sample()
    for after in (batch(4,["5","6","7"],True),batch(4,["5","bad","7"])):
        result=compare_autonomy(batch(1,["2","3","4"]),after,bank)
        assert not result["comparable"] and result["change_correct"] is None


def test_autonomy_requires_distinct_canonical_keys_and_matching_scope():
    from super_professeur.logos_practice_progression import compare_autonomy
    bank,batch=comparison_sample()
    b,a=batch(1,["2","3","4"]),batch(4,["5","6","7"])
    bank["4"]["canonical_problem_id"]="1"
    with pytest.raises(ValueError):
        compare_autonomy(b,a,bank)
    bank["4"]["canonical_problem_id"]="4"
    for i in ("4","5","6"):
        bank[i]["level"]=3
    with pytest.raises(ValueError):
        compare_autonomy(b,a,bank)


def test_autonomy_api_recomputes_distinct_batches():
    rows=[r for r in _bank().values() if r["topic"]=="mean" and r["language"]=="en" and r["level"]==2][:6]
    items=[{"lesson_id":r["id"],"answer":r["expected"],"assisted":False} for r in rows]
    c=TestClient(create_app())
    response=c.post("/practice/compare",json={"before":items[:3],"after":items[3:]})
    assert response.status_code==200 and response.json()["change_correct"]==0
    assert c.post("/practice/compare",json={"before":items[:3],"after":items[:3]}).status_code==422
