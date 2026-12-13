import asyncio
from super_professeur.sapiens_staged import staged_plan
from super_professeur.contracts import ModelResponse
from super_professeur.providers import ProviderError
from super_professeur.sapiens import Step,execute_plan

class Model:
    def __init__(self,answers):self.answers=iter(answers);self.calls=0
    async def generate(self,req):
        self.calls+=1
        answer=next(self.answers)
        if answer is None:raise ProviderError("offline")
        return ModelResponse(answer,"fake")

ADD='{"op":"add","a":"2","b":"3"}'
MUL='{"op":"multiply","a":"5","b":"4"}'
GOAL="add 2 and 3 then multiply the result by 4"

def test_scaffolded_and_routed():
    a,b=Model([None,MUL]),Model([ADD])
    r=asyncio.run(staged_plan([a,b],GOAL))
    assert r["status"]=="matched_scaffolded_plan" and r["model_calls"]==3
    assert not r["autonomous_planning"] and not r["verified"] and not r["executed"]
    steps=[Step(s["id"],s["tool"],s["inputs"],tuple(s["dependencies"])) for s in r["steps"]]
    assert execute_plan(steps,None)["steps"][-1]["output"]["result"]=="20"

def test_wrong_operands_same_result_rejected():
    m=Model(['{"op":"add","a":"4","b":"1"}'])
    r=asyncio.run(staged_plan([m],GOAL))
    assert r["status"]=="no_matching_proposal" and not r["steps"]

def test_unknown_abstains():
    m=Model([])
    r=asyncio.run(staged_plan([m],"explain history"))
    assert r["model_calls"]==0 and m.calls==0
