import asyncio
import json
from super_professeur.sapiens_compact_live import evaluate
from super_professeur.contracts import ModelResponse

def test_wrong_valid_plan_not_rewarded():
    class Model:
        async def generate(self,req):
            return ModelResponse('{"op":"add","a":"1","b":"2"}',"fake")
    r=asyncio.run(evaluate(Model(),20261214))
    assert r["inference_completed"]==5 and r["passed"]==0 and not r["general_intelligence_certified"]

def test_abstention_graded():
    class Model:
        async def generate(self,req):
            return ModelResponse('{"unsupported":true}',"fake")
    r=asyncio.run(evaluate(Model(),20261214))
    assert r["passed"]==1 and r["cases"][-1]["passed"]
