import asyncio
import json
import pytest
from super_professeur.contracts import ModelResponse
from super_professeur.scientific_agent import research,parse_action

class Model:
    def __init__(self,actions):
        self.actions=iter(actions)
        self.requests=[]
    async def generate(self,request):
        self.requests.append(json.loads(request.instruction))
        return ModelResponse(json.dumps(next(self.actions)),"fixture")

def run(actions,**kwargs):
    model=Model(actions)
    report=asyncio.run(research(model,"Study the identity",allow_inference=True,**kwargs))
    return model,report

def test_tool_loop():
    model,report=run([{"tool":"newton.identity","arguments":{"left":[1,2],"right":[1,2,0]}},{"finish":"The two polynomials are identical."}])
    assert report["status"]=="unverified_research_draft"
    assert report["calls"]==2
    assert report["journal"][0]["result"]["status"]=="polynomial_identity_proven"
    assert model.requests[1]["previous_results"][0]["tool"]=="newton.identity"
    assert len(report["sha256"])==64
    assert not report["scientific_claim_certified"]

@pytest.mark.parametrize("tool",["shell","prometheus.search"])
def test_restricted_tool(tool):
    _,report=run([{"tool":tool,"arguments":{}}])
    assert report["status"]=="tool_rejected"
    assert report["journal"]==[]

def test_budget():
    action={"tool":"cosmos.decay","arguments":{"rate":1,"initial":1}}
    _,report=run([action,action],max_calls=2)
    assert report["calls"]==2 and report["status"]=="incomplete"
    assert len(report["journal"])==2

def test_duplicate_key():
    with pytest.raises(ValueError):
        parse_action('{"finish":"a","finish":"b"}')

def test_invalid_arguments():
    _,report=run([{"tool":"newton.identity","arguments":{}}])
    assert report["status"]=="incomplete"
    assert report["error"]=="ValueError"

def test_permission():
    with pytest.raises(PermissionError):
        asyncio.run(research(Model([]),"Question"))
