import asyncio
import pytest
from super_professeur.sapiens_fresh_validation import fresh_indices,prompt_selection,evaluate
from super_professeur.sapiens_holdout import development_indices,holdout_indices
from super_professeur.sapiens_neural_profile import evaluate as old_evaluate
from super_professeur.sapiens_paired_reasoning import compare
from super_professeur.sapiens_specialist_live import MODEL,REVISION

ROWS=[{"question":"Add 2 and 3","answer":"SECRET_REFERENCE #### 5"} for _ in range(80)]
class Fake:
    def __init__(self,text):self.text=text
    async def generate_profile(self,question,system_prompt,budget):
        assert "SECRET_REFERENCE" not in question+system_prompt
        return {"text":self.text,"stop_reason":"eos","generated_tokens":8,
                "provider":MODEL+"@"+REVISION,"budget":budget}

def historical(old,new):
    baseline=asyncio.run(old_evaluate(Fake(old),ROWS))
    baseline.update(model=MODEL,revision=REVISION)
    return baseline,asyncio.run(compare(Fake(new),baseline,ROWS))

def test_fresh_split():
    indices=fresh_indices(1319)
    assert len(indices)==len(set(indices))==24
    assert not set(indices)&(set(development_indices(1319))|set(holdout_indices(1319)))
    assert indices==fresh_indices(1319)

def test_candidate_selected_only_for_gain():
    b,p=historical("4","5")
    s=prompt_selection(b,p,ROWS)
    assert s["selected"]=="candidate"
    r=asyncio.run(evaluate(Fake("5"),ROWS,s))
    assert r["correct"]==24 and r["direct_threshold_met"]
    assert not r["combined_quality_gate_passed"] and not r["independent_review"]

def test_keep_baseline_when_no_gain():
    b,p=historical("5","5")
    assert prompt_selection(b,p,ROWS)["selected"]=="baseline"

def test_keep_baseline_when_regression():
    b,p=historical("5","4")
    assert prompt_selection(b,p,ROWS)["selected"]=="baseline"

def test_tampered_score():
    b,p=historical("4","5")
    p["records"][0]["new_correct"]=False
    with pytest.raises(ValueError):prompt_selection(b,p,ROWS)

def test_wrong_split():
    b,p=historical("4","5")
    p["records"][0]["index"]=fresh_indices(len(ROWS))[0]
    with pytest.raises(ValueError):prompt_selection(b,p,ROWS)

def test_failed_fresh_threshold():
    b,p=historical("4","5")
    r=asyncio.run(evaluate(Fake("4"),ROWS,prompt_selection(b,p,ROWS)))
    assert r["correct"]==0 and not r["direct_threshold_met"]
