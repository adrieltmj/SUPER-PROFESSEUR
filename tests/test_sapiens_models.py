import asyncio
import pytest
from super_professeur.providers import ModelRouter,LocalModel,ProviderError,configured_provider
from super_professeur.contracts import ModelRequest,ModelResponse
from super_professeur.sapiens_live import evaluate_model,CASES
from super_professeur.sapiens import statistics

class Fake:
    def __init__(self,text=None):
        self.text=text;self.calls=0
    async def generate(self,request):
        self.calls+=1
        if self.text is None: raise ProviderError("offline")
        return ModelResponse(self.text,"fake")

def test_primary():
    a,b=Fake("ok"),Fake("fallback")
    r=asyncio.run(ModelRouter([a,b]).generate(ModelRequest("test")))
    assert r.text=="ok" and a.calls==1 and b.calls==0

def test_fallback():
    a,b=Fake(),Fake("ok")
    r=asyncio.run(ModelRouter([a,b]).generate(ModelRequest("test")))
    assert r.text=="ok" and a.calls==1 and b.calls==1

def test_all_unavailable():
    with pytest.raises(ProviderError):
        asyncio.run(ModelRouter([Fake(),Fake()]).generate(ModelRequest("test")))

def test_config():
    assert configured_provider() is None
    with pytest.raises(ValueError):configured_provider(None,"other")
    with pytest.raises(ValueError):configured_provider("same","same")

def test_live_diagnostic_with_fake_only():
    class Answer:
        async def generate(self,request):
            return ModelResponse(next(expected for _,prompt,expected in CASES if prompt==request.instruction),"fake")
    r=asyncio.run(evaluate_model(Answer()))
    assert r["passed"]==r["total"]==4 and not r["general_intelligence_certified"]

def test_statistics_bound():
    with pytest.raises(ValueError):statistics(["1/9999999999999999"])
