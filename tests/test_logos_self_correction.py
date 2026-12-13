import asyncio
from types import SimpleNamespace
import pytest
from super_professeur.logos_reasoning_pilot import curriculum
from super_professeur.logos_self_correction import correct
from super_professeur.providers import ProviderError

class FakeStudent:
    def __init__(self,outputs):
        self.outputs=iter(outputs)
        self.requests=[]
    async def generate(self,request):
        self.requests.append(request)
        value=next(self.outputs)
        if isinstance(value,Exception):
            raise value
        return SimpleNamespace(text=value)

def row():
    return curriculum()["transfer"][0]

def test_repair_then_verified():
    r=row()
    model=FakeStudent(["Réponse : 0",r["chosen"]])
    result=asyncio.run(correct(model,r))
    assert result["status"]=="verified"
    assert result["answer"]==r["chosen"]
    assert len(result["attempts"])==2
    assert result["attempts"][0]["status"]=="unsupported"
    assert result["requested_output_tokens"]==192
    assert r["chosen"] not in model.requests[1].instruction
    assert not result["training_performed"]

def test_wrong_derivation_with_correct_result_not_released():
    r=row()
    raw=r["chosen"].replace(";", " ; 999 = 1 ;",1)
    model=FakeStudent([raw,raw])
    result=asyncio.run(correct(model,r))
    assert result["status"]=="unverified"
    assert result["answer"] is None
    assert len(model.requests)==2

def test_budget_and_failure():
    r=row()
    model=FakeStudent(["bad"])
    result=asyncio.run(correct(model,r,max_attempts=3,token_budget=100))
    assert result["stop_reason"]=="token_budget"
    assert result["requested_output_tokens"]==96
    model=FakeStudent([ProviderError("unavailable")])
    assert asyncio.run(correct(model,r))["stop_reason"]=="provider_error"

def test_bounds_and_tampering():
    r=row()
    for kwargs in ({"max_attempts":4},{"max_attempts":True},{"token_budget":289}):
        with pytest.raises(ValueError):
            asyncio.run(correct(FakeStudent([]),r,**kwargs))
    with pytest.raises(ValueError):
        asyncio.run(correct(FakeStudent([]),{**r,"expected":"0"}))
