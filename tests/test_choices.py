import asyncio
import pytest
from super_professeur.sapiens_choices import options,select,propose
from super_professeur.sapiens_choices_live import evaluate
from super_professeur.sapiens import ReasoningError
from super_professeur.contracts import ModelResponse
from super_professeur.providers import ProviderError

Q="3 boxes have 8 items each. Remove 2."
class Fake:
    def __init__(self,text):self.text=text;self.calls=0
    async def generate(self,request):
        self.calls+=1
        assert "SECRET_REFERENCE" not in request.instruction
        if self.text is None:raise ProviderError("offline")
        return ModelResponse(self.text,"fake")

def test_options():
    rows=options(Q)
    assert 0<len(rows)<=36
    assert len({r["id"] for r in rows})==len(rows)
    assert all(set(r)=={"id","expression"} for r in rows)
    assert "(N1*N2)-N3" in [r["expression"] for r in rows]

def test_two_quantities():
    assert len(options("There are 8 and 3."))==6
    assert len(options("There are 8 and 0."))==5

def test_selected():
    key=next(c["id"] for c in options(Q) if c["expression"]=="(N1*N2)-N3")
    r=asyncio.run(propose(Fake(key),Q))
    assert r["answer"]=="22" and r["arithmetic_checked"]
    assert not r["verified"] and not r["semantic_verified"]

@pytest.mark.parametrize("text",["C0","C99","C1 or C2","C1\nC2","22","Answer: C1"])
def test_invalid(text):
    with pytest.raises(ReasoningError):select(text,options(Q))

def test_abstention():
    r=asyncio.run(propose(Fake("NONE"),Q))
    assert r["status"]=="abstained" and not r["verified"]

def test_no_coverage():
    f=Fake("C1")
    r=asyncio.run(propose(f,"Values 1 2 3 4"))
    assert r["model_calls"]==0 and f.calls==0

def test_outage():
    assert asyncio.run(propose(Fake(None),Q))["status"]=="provider_unavailable"

def test_coverage_not_accuracy():
    r=asyncio.run(evaluate(Fake("NONE"),[{"question":Q,"answer":"SECRET_REFERENCE #### 22"}],1))
    assert r["numeric_coverage"]==1 and r["correct"]==0
    assert not r["semantic_certification"]

def test_wrong_choice_not_verified():
    r=asyncio.run(propose(Fake("C1"),Q))
    assert r["status"]=="candidate" and not r["verified"]


def test_api_disabled_and_authenticated(tmp_path):
    from fastapi.testclient import TestClient
    from super_professeur.main import create_app
    from super_professeur.config import Settings
    with TestClient(create_app(Settings(database=str(tmp_path/"api.sqlite3")))) as c:
        path="/v1/sapiens/select-plan"
        assert c.post(path,json={"question":Q}).status_code==401
        creds={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=creds).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=creds).json()["access_token"]}
        assert c.post(path,json={"question":Q},headers=h).status_code==503
