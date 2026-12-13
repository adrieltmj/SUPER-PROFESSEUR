import asyncio
import pytest
from super_professeur.sapiens_word_neural import inspect_proposal,word_candidates
from super_professeur.sapiens import ReasoningError
from super_professeur.contracts import ModelResponse
from super_professeur.providers import ProviderError

QUESTION="3 boxes have 8 items each. Remove 2. How many remain?"

class Model:
    def __init__(self,answers):self.answers=iter(answers);self.calls=0
    async def generate(self,request):
        self.calls+=1
        value=next(self.answers)
        if value is None:raise ProviderError("offline")
        return ModelResponse(value,"fake")

@pytest.mark.parametrize("text",["(3*8)-2","Expression: 3*8-2"])
def test_expression_protocol(text):
    r=inspect_proposal(text,QUESTION)
    assert r["answer"]=="22" and r["arithmetic_checked"] and not r["semantic_verified"]

@pytest.mark.parametrize("text",["3*8-2=22","The answer is 3*8-2","3**8","3*8-2; 1","__import__('os')","3*8-2\n22"])
def test_no_prose_or_code(text):
    with pytest.raises(ReasoningError):inspect_proposal(text,QUESTION)

def test_no_invented_literals():
    assert inspect_proposal("3*8-4",QUESTION)["status"]=="ungrounded_operands"

def test_retry_only_for_malformed():
    m=Model(["bad format",'{"ops":[{"op":"multiply","a":"3","b":"8"},{"op":"subtract","a":"@1","b":"2"}]}'])
    r=asyncio.run(word_candidates([m],QUESTION))
    assert r["model_calls"]==2 and r["status"]=="single_candidate" and not r["verified"]
    assert r["trials"][0]["attempts"][0]["status"]=="invalid_proposal"

def test_bound():
    models=[Model(["bad","bad"]),Model(["bad","bad"])]
    r=asyncio.run(word_candidates(models,QUESTION))
    assert r["model_calls"]==4 and r["status"]=="no_candidate"

def test_no_retry_for_ungrounded():
    m=Model(["3*8-4"])
    r=asyncio.run(word_candidates([m],QUESTION))
    assert r["model_calls"]==1 and not r["candidates"]

def test_no_retry_for_provider_outage():
    m=Model([None])
    r=asyncio.run(word_candidates([m],QUESTION))
    assert r["model_calls"]==1 and r["trials"][0]["status"]=="provider_unavailable"

def test_same_wrong_expression_not_verified():
    r=asyncio.run(word_candidates([Model(["3+8-2"]),Model(["3+8-2"])],QUESTION))
    assert r["status"]=="matching_candidates" and not r["verified"]
    assert r["candidates"][0]["answer"]=="9"

def test_single_number_is_not_semantically_verified():
    r=inspect_proposal("8",QUESTION)
    assert r["answer"]=="8" and not r["semantic_verified"]
