import asyncio
from super_professeur.sapiens_staged_live import evaluate
from super_professeur.contracts import ModelResponse

class Reject:
    async def generate(self,req):return ModelResponse('{"unsupported":true}',"fake")

def test_live_report_does_not_count_guard_as_model_quality():
    r=asyncio.run(evaluate([Reject(),Reject()]))
    assert r["passed"]==0 and r["total"]==3 and r["guard_passed"]
    assert r["fallback_attempts"]==3 and r["model_calls"]==6 and not r["autonomous_planning"]
