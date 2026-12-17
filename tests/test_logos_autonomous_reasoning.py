import asyncio
import json
import pytest
from super_professeur.contracts import ModelResponse
from super_professeur.logos_metacognition import Check
from super_professeur.logos_autonomous_reasoning import select_mode, solve

class Model:
    def __init__(self,answers):
        self.answers=iter(answers)
        self.requests=[]
    async def generate(self,request):
        self.requests.append(json.loads(request.instruction))
        return ModelResponse(next(self.answers),"fixture")

PLAN=json.dumps([{"id":"a","task":"derive","depends_on":[]},{"id":"b","task":"check","depends_on":["a"]}])

def test_modes():
    assert select_mode("problem",difficulty=1)=="instant"
    assert select_mode("problem",difficulty=5,max_mode="frontier")=="frontier"
    assert select_mode("problem",difficulty=5,max_mode="thinking")=="thinking"

def test_dependencies_and_unverified_status():
    model=Model([PLAN,"first","second","draft"])
    report=asyncio.run(solve(model,"problem",allow_inference=True))
    assert model.requests[2]["dependencies"]=={"a":"first"}
    assert report["calls"]==4
    assert report["status"]=="unverified_draft"
    assert not report["knowledge_promotion_authorized"]

def test_scoped_revision():
    model=Model([PLAN,"first","second","wrong","corrected"])
    async def verifier(q,a):
        return Check("pass" if a=="corrected" else "fail","fixture","check answer")
    report=asyncio.run(solve(model,"problem",difficulty=3,verifier=verifier,allow_inference=True))
    assert report["status"]=="scoped_check_passed"
    assert report["draft"]=="corrected"
    assert len(report["checks"])==2
    assert not report["general_correctness_certified"]

def test_failed_draft():
    async def verifier(q,a):
        return Check("fail","fixture","wrong")
    report=asyncio.run(solve(Model([PLAN,"a","b","wrong"]),"problem",verifier=verifier,allow_inference=True))
    assert report["status"]=="rejected_draft"

def test_invalid_plan():
    report=asyncio.run(solve(Model(["not JSON"]),"problem",allow_inference=True))
    assert report["status"]=="incomplete" and report["calls"]==1

def test_permission():
    with pytest.raises(PermissionError):
        asyncio.run(solve(Model([]),"problem"))
