import asyncio
from super_professeur.sapiens_continuous import decision,indexed_stage
from super_professeur.sapiens_profile_holdout import run
from super_professeur.sapiens_specialist_live import MODEL,REVISION
from super_professeur.contracts import ModelResponse
from super_professeur.providers import ProviderError

ROWS=[{"question":"Add 2 and 3","answer":"SECRET_REFERENCE #### 5"} for _ in range(50)]
class Direct:
    def __init__(self,answer="5"):self.answer=answer
    async def generate_profile(self,question,system_prompt,budget):
        assert "SECRET_REFERENCE" not in question+system_prompt
        return {"text":self.answer,"stop_reason":"eos","generated_tokens":8,
                "provider":MODEL+"@"+REVISION,"budget":budget}

class Indexed:
    def __init__(self,answer="N1+N2"):self.answer=answer;self.calls=0
    async def generate(self,request):
        self.calls+=1
        assert "SECRET_REFERENCE" not in request.instruction
        if self.answer is None:raise ProviderError("offline")
        return ModelResponse(self.answer,"fake")

def test_pass_advances_without_certification():
    report=asyncio.run(run(Direct(),ROWS))
    assert decision(report,ROWS,"success")["advance"]
    m=Indexed()
    r=asyncio.run(indexed_stage(report,ROWS,"success",lambda:m))
    assert r["combined_profile_thresholds_met"] and m.calls==24
    assert r["next_stage"]=="independent_review" and not r["sapiens_complete"]
    assert not r["automatic_release"]

def test_red_gate_never_loads_model():
    report=asyncio.run(run(Direct("99"),ROWS))
    def forbidden():raise AssertionError("Model must not load")
    r=asyncio.run(indexed_stage(report,ROWS,"success",forbidden))
    assert r["status"]=="blocked" and r["model_calls"]==0

def test_failed_upstream_never_advances():
    report=asyncio.run(run(Direct(),ROWS))
    for status in ("failure","cancelled","timed_out","in_progress"):
        assert not decision(report,ROWS,status)["advance"]

def test_tampered_report_never_advances():
    report=asyncio.run(run(Direct(),ROWS))
    report["records"][0]["generation"]["text"]="999"
    assert not decision(report,ROWS,"success")["advance"]

def test_incorrect_indexed_stops():
    report=asyncio.run(run(Direct(),ROWS))
    r=asyncio.run(indexed_stage(report,ROWS,"success",lambda:Indexed("N1*N2")))
    assert not r["combined_profile_thresholds_met"] and r["indexed_correct"]==0
    assert r["next_stage"]=="diagnose_indexed_failure"

def test_provider_error_stops():
    report=asyncio.run(run(Direct(),ROWS))
    r=asyncio.run(indexed_stage(report,ROWS,"success",lambda:Indexed(None)))
    assert not r["checks"]["indexed_no_provider_error"]
    assert not r["combined_profile_thresholds_met"]
