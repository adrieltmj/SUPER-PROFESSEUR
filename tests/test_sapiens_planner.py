import asyncio
import json
import pytest
from super_professeur.sapiens_planner import parse_plan,propose_plan
from super_professeur.sapiens import ReasoningError
from super_professeur.contracts import ModelResponse

def valid():
    return {"steps":[{"id":"a","tool":"arithmetic","inputs":{"operation":"add","a":"1","b":"2"},"dependencies":[]}]}

def test_valid_plan():
    assert parse_plan(json.dumps(valid()))[0].tool=="arithmetic"

@pytest.mark.parametrize("payload",["not JSON",'{"steps":null}','{"steps":[],"extra":1}', '{"steps":[{"id":"x","tool":"shell","inputs":{},"dependencies":[]}]}','{"steps":[{"id":"x","tool":"logic","inputs":{},"dependencies":["x"]}]}','{"steps":[{"id":3,"tool":"logic","inputs":{},"dependencies":[]}]}'])
def test_invalid(payload):
    with pytest.raises(ReasoningError):parse_plan(payload)

def test_no_execution():
    class Model:
        async def generate(self,request):return ModelResponse(json.dumps(valid()),"fake")
    r=asyncio.run(propose_plan(Model(),"Add one and two"))
    assert r["status"]=="unverified_model_plan" and not r["executed"] and not r["verified"]

def test_unparseable():
    class Model:
        async def generate(self,request):return ModelResponse("not a plan","fake")
    assert asyncio.run(propose_plan(Model(),"test"))["status"]=="invalid_model_plan"

def test_unsupported():
    class Model:
        async def generate(self,request):return ModelResponse('{"steps":[]}',"fake")
    assert asyncio.run(propose_plan(Model(),"test"))["status"]=="unsupported_goal"
