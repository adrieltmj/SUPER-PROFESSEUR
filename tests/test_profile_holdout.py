import asyncio
import pytest
from super_professeur.sapiens_profile_holdout import run,acceptance
from super_professeur.sapiens_profile_audit import audit
from super_professeur.sapiens_neural_profile import evaluate
from super_professeur.sapiens_specialist_live import MODEL,REVISION

class Fake:
    def __init__(self,text=r"\[\boxed{5}\]"):self.text=text
    async def generate_profile(self,question,system_prompt,budget):
        assert "SECRET_REFERENCE" not in question+system_prompt
        return {"text":self.text,"stop_reason":"eos","generated_tokens":8,
                "provider":MODEL+"@"+REVISION,"budget":budget}

ROWS=[{"question":"Add 2 and 3","answer":"SECRET_REFERENCE #### 5"} for _ in range(50)]

def test_holdout_passes_direct_only():
    r=asyncio.run(run(Fake(),ROWS))
    assert r["acceptance"]["direct_diagnostic_passed"]
    assert not r["acceptance"]["combined_quality_gate_passed"]
    assert not r["development_sample_reused"]
    assert not set(r["excluded_indices"]) & {x["index"] for x in r["records"]}

def test_wrong_reference_rejected():
    r=asyncio.run(run(Fake(),ROWS))
    r["records"][0]["expected"]="999"
    assert not acceptance(r,ROWS)["direct_diagnostic_passed"]

def test_wrong_output_rejected():
    r=asyncio.run(run(Fake(),ROWS))
    r["records"][0]["generation"]["text"]="999"
    assert not acceptance(r,ROWS)["direct_diagnostic_passed"]

def test_wrong_profile_rejected():
    r=asyncio.run(run(Fake(),ROWS))
    r["budget"]=384
    assert not acceptance(r,ROWS)["direct_diagnostic_passed"]

def test_bad_split_rejected():
    r=asyncio.run(run(Fake(),ROWS))
    r["records"][0]["index"]=r["excluded_indices"][0]
    assert not acceptance(r,ROWS)["direct_diagnostic_passed"]

def test_incorrect_answers_fail():
    r=asyncio.run(run(Fake("6"),ROWS))
    assert r["acceptance"]["correct"]==0
    assert not r["acceptance"]["direct_diagnostic_passed"]

def test_historical_regrading_no_inference():
    r=asyncio.run(evaluate(Fake(),ROWS))
    r.update(model=MODEL,revision=REVISION)
    result=audit(r,ROWS)
    assert result["old_grader_correct"]==0 and result["new_grader_correct"]==12
    assert result["new_inference_calls"]==0

def test_historical_reference_tamper():
    r=asyncio.run(evaluate(Fake(),ROWS))
    r.update(model=MODEL,revision=REVISION)
    r["records"][0]["expected"]="6"
    with pytest.raises(ValueError):audit(r,ROWS)

def test_duplicate_explicit_indices():
    with pytest.raises(ValueError):asyncio.run(evaluate(Fake(),ROWS,count=2,indices=[1,1]))
