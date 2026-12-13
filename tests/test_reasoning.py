import asyncio
import pytest
from super_professeur.math_tools import arithmetic,solve_linear
from super_professeur.providers import LocalModel,ProviderError,draft_explanation
from super_professeur.contracts import ModelRequest
from super_professeur.knowledge import Knowledge
from super_professeur.storage import Store
from super_professeur.main import create_app
from super_professeur.config import Settings
from fastapi.testclient import TestClient

@pytest.mark.parametrize("a,b,c,answer",[("2","6","14","4"),("3","0","1","1/3"),("0.5","2","3","2")])
def test_exact_equations(a,b,c,answer):
    result=solve_linear(a,b,c)
    assert result["solution"]==answer and result["verified"]

def test_degenerate():
    assert solve_linear("0","1","1")["kind"]=="infinite"
    assert solve_linear("0","1","2")["kind"]=="none"

def test_exact_arithmetic():
    assert arithmetic("add","0.1","0.2")["result"]=="3/10"

@pytest.mark.parametrize("bad",["__import__('os')","1e99999","1/0","NaN","9"*31])
def test_numeric_rejection(bad):
    with pytest.raises(ValueError):
        arithmetic("add",bad,"1")

def test_division_zero():
    with pytest.raises(ValueError):
        arithmetic("divide","1","0")

def test_provider_contract():
    def fake(payload):
        assert payload["stream"] is False and payload["options"]["num_predict"]==512
        return {"response":"Questions à vérifier","done":True}
    result=asyncio.run(LocalModel("test-model",send=fake).generate(ModelRequest("Bonjour")))
    assert result.provider=="ollama-local:test-model"

def test_provider_rejects_incomplete():
    with pytest.raises(ProviderError):
        asyncio.run(LocalModel("test-model",send=lambda p:{"response":"partial","done":False}).generate(ModelRequest("Bonjour")))

def test_draft_unverified(tmp_path):
    store=Store(str(tmp_path/"test.sqlite3"));store.initialize()
    k=Knowledge(store);k.initialize()
    model=LocalModel("test-model",send=lambda p:{"response":"Une question","done":True})
    result=asyncio.run(draft_explanation(model,k,"variables"))
    assert result["status"]=="unverified_model_draft" and not result["eligible_for_teaching_as_fact"]
    assert result["references"]

def test_routes_disabled_by_default(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"test.sqlite3")))) as c:
        p={"username":"student","password":"long-test-password"}
        c.post("/auth/register",json=p)
        h={"Authorization":"Bearer "+c.post("/auth/login",json=p).json()["access_token"]}
        assert c.post("/v1/model/draft",json={"topic":"variables"},headers=h).status_code==503
        result=c.post("/v1/math/linear",json={"a":"2","b":"6","c":"14"},headers=h)
        assert result.json()["solution"]=="4"
        assert c.post("/v1/math/linear",json={"a":"eval(1)","b":"6","c":"14"},headers=h).status_code==422
