import pytest
from super_professeur.logos_generalization import cases,score,summarize
from super_professeur.logos_expansion import curriculum_v4
from super_professeur.logos_reasoning_pilot import curriculum

def test_separate_bilingual_holdout():
    rows=cases()
    assert len(rows)==64
    assert len({r["problem_id"] for r in rows})==32
    assert all(r["training_eligible"] is False for r in rows)
    previous=sum(curriculum().values(),[])+sum(curriculum_v4().values(),[])
    assert not ({r["prompt"] for r in rows}&{r["prompt"] for r in previous})
    for r in rows:
        assert score(r,"Answer: "+r["expected"])["correct"]
    result=summarize([{"id":r["id"],"raw":r["expected"]} for r in rows])
    assert result["overall"]["correct"]==64
    assert result["both_languages_correct"]==32
    assert not result["automatic_promotion"]

def test_recompute_scores_and_reject_missing_cases():
    rows=cases()
    raw=[{"id":r["id"],"raw":"unknown","correct":True} for r in rows]
    assert summarize(raw)["overall"]["correct"]==0
    with pytest.raises(ValueError):
        summarize(raw[:-1])
    with pytest.raises(ValueError):
        summarize(list(reversed(raw)))
