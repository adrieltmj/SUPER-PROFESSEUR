import asyncio
import pytest
from super_professeur.contracts import ModelResponse
from super_professeur.providers import ProviderError
from super_professeur.sapiens_independent import DOMAINS, collect, digest, grade

IDENTITY = "test@revision"
def suite():
    prompts = [{"id": f"{d}-{i}", "domain": d, "prompt": f"Question {d} {i}"}
               for d in DOMAINS for i in range(5)]
    key = {p["id"]: {"kind": "rational", "expected": "2", "critical": i < 3}
           for i, p in enumerate(prompts)}
    return prompts, key

class Fake:
    async def generate(self, request):
        assert request.instruction.startswith("Question ")
        assert request.max_output_tokens == 128
        return ModelResponse("2.0", IDENTITY)

def fixture():
    p, k = suite()
    r = asyncio.run(collect(Fake(), p, digest(k), IDENTITY))
    return p, k, r

def test_objective_pass_not_independent_certification():
    p, k, r = fixture()
    result = grade(p, k, r, IDENTITY, digest(k))
    assert result["objective_thresholds_met"]
    assert not result["independent_provenance_verified"]
    assert not result["inference_authenticated"]
    assert not result["automatic_promotion"]

def test_critical_failure_blocks_even_with_high_score():
    p, k, r = fixture()
    r["records"][0]["output"] = "3"
    assert not grade(p, k, r, IDENTITY, digest(k))["objective_thresholds_met"]

def test_weak_domain_blocks():
    p, k, r = fixture()
    r["records"][-1]["output"] = r["records"][-2]["output"] = "3"
    assert not grade(p, k, r, IDENTITY, digest(k))["objective_thresholds_met"]

@pytest.mark.parametrize("change", ["key", "identity", "prompt", "missing", "duplicate", "fake_bool"])
def test_tampered_inputs(change):
    p, k, r = fixture()
    commitment = digest(k)
    if change == "key":
        k[p[0]["id"]]["expected"] = "3"
    elif change == "identity":
        r["model_identity"] = "other"
    elif change == "prompt":
        p[0]["prompt"] = "changed"
    elif change == "missing":
        r["records"].pop()
    elif change == "duplicate":
        r["records"][1] = r["records"][0]
    else:
        r["records"][0]["completed"] = 1
    with pytest.raises(ValueError):
        grade(p, k, r, IDENTITY, commitment)

def test_provider_failure_blocks():
    p, k = suite()
    class Offline:
        async def generate(self, request):
            raise ProviderError("offline")
    r = asyncio.run(collect(Offline(), p, digest(k), IDENTITY))
    assert not grade(p, k, r, IDENTITY, digest(k))["objective_thresholds_met"]

def test_small_suite_does_not_pass():
    p, k = suite()
    p = p[:3]
    k = {x["id"]: k[x["id"]] for x in p}
    r = asyncio.run(collect(Fake(), p, digest(k), IDENTITY))
    assert not grade(p, k, r, IDENTITY, digest(k))["objective_thresholds_met"]
