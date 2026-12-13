import asyncio
from super_professeur.sapiens_semantic_live import evaluate
from super_professeur.contracts import ModelResponse
from super_professeur.providers import ProviderError
from super_professeur.hybrid import answer_question

def test_followup_regression():
    r=answer_question("puis multiplie le résultat par 4",None,"5")
    assert r["answer"]=="20" and r["independent_computational_checks"]

def test_guard_not_neural_score():
    class Wrong:
        async def generate(self,request):return ModelResponse('{"unsupported":true}',"fake")
    r=asyncio.run(evaluate(Wrong(),123))
    assert r["neural_passed"]==0 and r["neural_calls"]==4
    assert r["guard_passed"]==2 and not r["external_evaluation"]

def test_provider_failure_not_quality_success():
    class Offline:
        async def generate(self,request):raise ProviderError("offline")
    r=asyncio.run(evaluate(Offline(),123))
    assert r["provider_errors"]==4 and r["neural_passed"]==0

def test_check_scope():
    r=answer_question("moyenne de 2,4,6",None)
    assert r["answer"]=="4" and not r["independent_computational_checks"]
