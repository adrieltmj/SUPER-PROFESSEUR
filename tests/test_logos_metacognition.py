import asyncio
import json
from types import SimpleNamespace
import pytest
from super_professeur.logos_metacognition import Check, parse_critique, review
from super_professeur.providers import ProviderError

CRITIQUE=json.dumps({"issues":["Check assumptions"],"contradictions":[],"uncertainty":["Limited evidence"]})

class Model:
    def __init__(self, critique=CRITIQUE):
        self.calls=0
        self.critique=critique
    async def generate(self,request):
        self.calls+=1
        return SimpleNamespace(text=self.critique if self.calls==1 else "Revised answer")

def run(model,**kw):
    return asyncio.run(review(model,"Question","Original draft",allow_inference=True,**kw))

def test_revision_is_not_certification():
    report=run(Model())
    assert report["status"]=="unverified_revision"
    assert report["candidate"]=="Revised answer"
    assert report["calls"]==2
    assert report["verified"] is False

@pytest.mark.parametrize("raw",["{}","[]",'{"issues":[],"issues":[],"contradictions":[],"uncertainty":[]}','{"issues":[1],"contradictions":[],"uncertainty":[]}'])
def test_invalid_critique(raw):
    with pytest.raises(ValueError):
        parse_critique(raw)
    report=run(Model(raw))
    assert report["candidate"] is None
    assert report["errors"]==["invalid_critique"]

@pytest.mark.parametrize("status,expected",[("pass","scoped_check_passed"),("fail","revision_rejected"),("not_checked","unverified_revision")])
def test_external_check(status,expected):
    async def verifier(question,candidate):
        assert candidate=="Revised answer"
        return Check(status,"test-only","fixed fixture")
    report=run(Model(),verifier=verifier)
    assert report["status"]==expected
    assert report["check"]["status"]==status
    assert report["verified"] is False

def test_verifier_failure():
    async def verifier(question,candidate):
        raise RuntimeError("unavailable")
    report=run(Model(),verifier=verifier)
    assert report["status"]=="unverified_revision"
    assert "verifier_failed" in report["errors"]

def test_permission():
    model=Model()
    with pytest.raises(PermissionError):
        asyncio.run(review(model,"Q","Draft"))
    assert model.calls==0

def test_provider_failure():
    class Broken:
        async def generate(self,request):
            raise ProviderError("unavailable")
    report=run(Broken())
    assert report["status"]=="incomplete"
    assert report["errors"]==["ProviderError"]
