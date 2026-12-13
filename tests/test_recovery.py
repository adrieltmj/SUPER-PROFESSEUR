import asyncio
from super_professeur.sapiens_recovery_live import evaluate
from super_professeur.contracts import ModelResponse
from super_professeur.sapiens_proofs import consistency
from super_professeur.sapiens import ReasoningError
import pytest

class Fake:
    def __init__(self):self.answers=iter([
        '{"op":"add","a":"7","b":"9"}',
        '{"op":"multiply","a":"16","b":"3"}',
        '{"op":"multiply","a":"6","b":"8"}',
        '{"op":"subtract","a":"48","b":"7"}'])
    async def generate(self,request):return ModelResponse(next(self.answers),"fake")

def test_recovery_report():
    r=asyncio.run(evaluate(Fake()))
    assert r["passed"]==2 and r["controlled_primary_failures"] and not r["autonomous_planning"]
    assert all(x["fallback_attempts"]==2 for x in r["cases"])

def test_bounded_malformed_premise():
    expr="P"
    for _ in range(30):expr=["not",expr]
    with pytest.raises(ReasoningError):consistency([expr])
