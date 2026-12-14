import asyncio
import pytest
from super_professeur.logos_v3_provider import VerifiedV3
from super_professeur.contracts import ModelRequest
from super_professeur.providers import ProviderError

def test_load_requires_permission(tmp_path):
    with pytest.raises(ValueError,match="authorization"):
        VerifiedV3.load(tmp_path/"missing")

def test_load_rejects_missing_pinned_adapter_before_gpu(tmp_path):
    with pytest.raises(ValueError,match="directory"):
        VerifiedV3.load(tmp_path/"missing",confirm=True)

def test_request_bounds_and_busy_model():
    p=VerifiedV3(model=None,tokenizer=None,torch=None)
    for req in (ModelRequest("x"*1025),ModelRequest("x",385)):
        with pytest.raises(ProviderError,match="limits"):
            asyncio.run(p.generate(req))
    with p._lock:
        with pytest.raises(ProviderError,match="busy"):
            asyncio.run(p.generate(ModelRequest("x",1)))
    assert not p._lock.locked()


def test_real_v3_teaching_service_opt_in():
    """G6 integration only; explicitly authorized operator, existing local GPU/cache.
    
    This test measures service behavior, not accuracy, pedagogy, or G7 qualification.
    It must never be activated in ordinary CI.
    """
    import os
    if os.environ.get("LOGOS_V3_G6_CONFIRM")!="1":
        pytest.skip("Real V3 G6 integration requires explicit operator authorization")
    adapter=os.environ.get("LOGOS_V3_G6_ADAPTER")
    if not adapter:
        pytest.fail("Authorized G6 run requires a local pinned adapter path")
    from fastapi.testclient import TestClient
    from super_professeur.logos_omega_teaching_api import create_app
    from super_professeur.logos_v3_provider import PROVIDER
    provider=VerifiedV3.load(adapter,confirm=True)
    assert not any(p.requires_grad for p in provider._model.parameters())
    assert not provider._model.training
    assert all(p.device.type=="cuda" and p.device.index==0 for p in provider._model.parameters())
    with TestClient(create_app(experimental_provider=provider)) as client:
        h=client.get("/health").json()
        assert h["status"]=="ready"
        assert h["neural_available"] is True and h["neural_certified"] is False
        assert h["training_enabled"] is False and h["external_validation"] is False
        for language,question,draft in (
            ("fr","Résous 3x + 2 = 11.","Explique brièvement le rôle du dénominateur d'une fraction, en une phrase."),
            ("en","Solve 3x + 2 = 11.","Briefly explain the role of the denominator of a fraction, in one sentence."),
        ):
            r=client.post("/question",json={"question":question,"language":language})
            assert r.status_code==200
            verified=r.json()
            assert verified["status"]=="verified_calculation" and verified["answer"]=="3"
            assert verified["neural_used"] is False
            r=client.post("/experimental/draft",json={"question":draft,"language":language})
            assert r.status_code==200, "Actual V3 draft unavailable"
            result=r.json()
            assert result["status"]=="unverified_neural_draft" and result["provider"]==PROVIDER
            assert isinstance(result["draft"],str) and 0<len(result["draft"].strip())<=4096
            for key in ("verified","external_validation","eligible_for_teaching_as_fact","training_performed","automatic_promotion"):
                assert result[key] is False
        assert client.post("/question",json={"question":"What is photosynthesis?","language":"en"}).json()["status"]=="abstained"
    assert not any(p.requires_grad for p in provider._model.parameters())
