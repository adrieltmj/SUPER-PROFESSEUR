import asyncio
import pytest
from super_professeur.sapiens_semantic import expected_plan,fingerprint,parse_sequence_proposal,guarded_proposal
from super_professeur.sapiens_sequence_benchmark import evaluate
from super_professeur.hybrid import answer_question
from super_professeur.sapiens import ReasoningError
from super_professeur.contracts import ModelResponse
from super_professeur.providers import ProviderError

GOOD='{"ops":[{"op":"add","a":"2","b":"3"},{"op":"multiply","a":"@1","b":"4"}]}'
WRONG='{"ops":[{"op":"add","a":"4","b":"1"},{"op":"multiply","a":"@1","b":"4"}]}'
GOAL="add 2 and 3 then multiply the result by 4"

class Fake:
    def __init__(self,value):self.value=value;self.calls=0
    async def generate(self,request):
        self.calls+=1
        if self.value is None:raise ProviderError("offline")
        return ModelResponse(self.value,"fake")

def test_composition():
    r=answer_question(GOAL,None)
    assert r["answer"]=="20" and r["verified"] and len(r["trace"])==2

def test_fingerprints():
    target=fingerprint(expected_plan(GOAL).steps)
    assert fingerprint(parse_sequence_proposal(GOOD))==target
    # Both candidate plans produce 20; only one represents the requested operands.
    assert fingerprint(parse_sequence_proposal(WRONG))!=target
    assert fingerprint(parse_sequence_proposal('{"ops":[{"op":"add","a":"3","b":"2"},{"op":"multiply","a":"4","b":"@1"}]}'))==target

def test_fallback():
    a,b=Fake(WRONG),Fake(GOOD)
    r=asyncio.run(guarded_proposal([a,b],GOAL))
    assert r["status"]=="matched_proposal" and r["trials"][0]["status"]=="semantic_mismatch"
    assert not r["executed"] and not r["verified"] and a.calls==b.calls==1

def test_abstain_no_model_calls():
    m=Fake(GOOD)
    r=asyncio.run(guarded_proposal([m],"Explain the Roman Empire"))
    assert r["status"]=="unsupported_goal" and m.calls==0

def test_no_matching():
    r=asyncio.run(guarded_proposal([Fake(None),Fake(WRONG)],GOAL))
    assert r["status"]=="no_matching_proposal" and not r["steps"]

@pytest.mark.parametrize("text",[
'{"ops":[{"op":"add","a":"@1","b":"2"}]}',
'{"ops":[{"op":"add","a":"1","b":"2"},{"op":"add","a":"3","b":"4"}]}',
'{"ops":[{"op":"add","a":"1","b":"2","extra":1}]}',
'{"ops":[{"op":"shell","a":"1","b":"2"}]}',
'{"ops":[{"op":"add","a":"1","b":"2","b":"3"}]}',
'{"unsupported":1}',
'{"ops":[{"op":"divide","a":"NaN","b":"2"}]}'])
def test_invalid(text):
    with pytest.raises(ReasoningError):parse_sequence_proposal(text)

def test_generated():
    r=evaluate(None)
    assert r["passed"]==r["total"]==164,r["failures"]
