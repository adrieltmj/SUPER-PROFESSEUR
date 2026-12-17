import asyncio
import json
from types import SimpleNamespace
import pytest
from super_professeur.logos_deep_thinking import deliberate, parse_plan, MODES
from super_professeur.providers import ProviderError

PLAN=json.dumps([{"id":"a","task":"Define assumptions","depends_on":[]},{"id":"b","task":"Solve","depends_on":["a"]}])

class Model:
    def __init__(self):
        self.calls=[]
    async def generate(self,request):
        self.calls.append(request)
        return SimpleNamespace(text=PLAN if len(self.calls)==1 else "Draft answer")

def test_plan():
    assert len(parse_plan(PLAN))==2

@pytest.mark.parametrize("raw",["[]",'[{"id":"a","task":"x","depends_on":["a"]}]','[{"id":"a","id":"b","task":"x","depends_on":[]}]'])
def test_invalid_plan(raw):
    with pytest.raises(ValueError):
        parse_plan(raw)

@pytest.mark.parametrize("mode",list(MODES))
def test_modes(mode):
    model=Model()
    result=asyncio.run(deliberate(model,"Test question",mode,allow_inference=True))
    b=MODES[mode]
    assert result["calls"]==1+b.candidates+int(b.candidates>1)+b.revisions
    assert len(result["candidates"])==b.candidates
    assert len(result["revisions"])==b.revisions
    assert all(r.max_output_tokens==b.tokens for r in model.calls)
    assert result["status"]=="unverified_draft"
    assert not result["verified"]

def test_requires_permission():
    model=Model()
    with pytest.raises(PermissionError):
        asyncio.run(deliberate(model,"Question"))
    assert not model.calls

def test_provider_failure():
    class Broken:
        async def generate(self,request):
            raise ProviderError("unavailable")
    result=asyncio.run(deliberate(Broken(),"Question",allow_inference=True))
    assert result["status"]=="incomplete"
    assert result["errors"]==["ProviderError"]
    assert not result["verified"]
