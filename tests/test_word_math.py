import asyncio
import pytest
from super_professeur.hybrid import answer_question
from super_professeur.sapiens_word_benchmark import evaluate
from super_professeur.sapiens_word_neural import inspect_proposal,word_candidates,grounded_numbers
from super_professeur.contracts import ModelResponse
from super_professeur.providers import ProviderError
from super_professeur.sapiens_word_live import evaluate as evaluate_live
from fastapi.testclient import TestClient
from super_professeur.main import create_app
from super_professeur.config import Settings

@pytest.mark.parametrize("question,answer",[
("calcule 25 % de 80","20"),("price of 120 after a discount of 15%","102"),
("augmente 80 de 25 %","100"),("share 10 equally among 4 people","5/2"),
("coût de 8 articles à 2.5 chacun","20"),("unit price of 4 items costing 10 in total","5/2"),
("total de 3 boîtes de 8 objets et 2 objets supplémentaires","26")])
def test_exact_words(question,answer):
    r=answer_question(question,None)
    assert r["answer"]==answer and r["independent_computational_checks"]

def test_generated():
    r=evaluate()
    assert r["passed"]==r["total"]==213,r["failures"]

GOOD='{"ops":[{"op":"multiply","a":"3","b":"8"},{"op":"subtract","a":"@1","b":"2"}]}'
OTHER='{"ops":[{"op":"add","a":"3","b":"8"},{"op":"subtract","a":"@1","b":"2"}]}'
QUESTION="3 boxes have 8 items each. Remove 2. How many remain?"

def test_checked_but_unverified():
    r=inspect_proposal(GOOD,QUESTION)
    assert r["answer"]=="22" and r["arithmetic_checked"] and not r["semantic_verified"]

def test_ungrounded():
    assert inspect_proposal(GOOD,"4 boxes have 8 items each. Remove 2.")["status"]=="ungrounded_operands"

def test_zero_division():
    r=inspect_proposal('{"ops":[{"op":"divide","a":"3","b":"0"}]}',QUESTION)
    assert r["status"]=="calculation_unresolved"

def test_grounding():
    from fractions import Fraction
    stated,allowed=grounded_numbers("Cost 1,200.50 dollars and 5% off")
    assert stated=={Fraction("1200.50"),Fraction(5)}
    assert Fraction(100) in allowed and Fraction(200) not in allowed

class Fake:
    def __init__(self,text):self.text=text;self.calls=0
    async def generate(self,request):
        self.calls+=1
        assert "SECRET_REFERENCE" not in request.instruction
        if self.text is None:raise ProviderError("offline")
        return ModelResponse(self.text,"fake")

def test_candidate_agreement_not_truth():
    r=asyncio.run(word_candidates([Fake(GOOD),Fake(GOOD)],QUESTION))
    assert r["status"]=="matching_candidates" and not r["verified"] and not r["eligible_for_teaching_as_fact"]

def test_candidate_disagreement():
    r=asyncio.run(word_candidates([Fake(GOOD),Fake(OTHER)],QUESTION))
    assert r["status"]=="different_candidates" and len(r["candidates"])==2

def test_fallback_and_no_numeric():
    m=Fake(GOOD)
    r=asyncio.run(word_candidates([Fake(None),m],QUESTION))
    assert r["status"]=="single_candidate"
    r=asyncio.run(word_candidates([m],"Explain gravity"))
    assert r["model_calls"]==0 and m.calls==1

def test_external_no_answer_leak():
    r=asyncio.run(evaluate_live(Fake(GOOD),[{"question":QUESTION,"answer":"SECRET_REFERENCE #### 22"}],count=1))
    assert r["passed"]==1 and r["candidate_count"]==1 and not r["training_contamination_ruled_out"]

def test_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"api.sqlite3")))) as c:
        p={"username":"student","password":"long-test-password"}
        assert c.post("/v1/sapiens/word-plan",json={"question":QUESTION}).status_code==401
        c.post("/auth/register",json=p)
        h={"Authorization":"Bearer "+c.post("/auth/login",json=p).json()["access_token"]}
        assert c.post("/v1/sapiens/word-plan",headers=h,json={"question":QUESTION}).status_code==503
        assert c.post("/v1/sapiens/ask",headers=h,json={"question":"calcule 25 % de 80"}).json()["answer"]=="20"


def test_malformed_grouping_not_split_into_operands():
    assert grounded_numbers("Cost 1,2 dollars")[0]==set()
