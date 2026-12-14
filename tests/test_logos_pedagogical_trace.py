import copy
import pytest
from fastapi.testclient import TestClient
from super_professeur.logos_omega_reasoning import solve
from super_professeur.logos_pedagogical_trace import pedagogical_trace
from super_professeur.logos_omega_teaching_api import create_app


@pytest.mark.parametrize("language", ["fr", "en"])
@pytest.mark.parametrize("domain,operands,answer,count", [
    ("linear_equation", [3, 2, 11], "3", 2),
    ("mean", [-3, 8, 13], "6", 2),
    ("fraction_addition", ["1/3", "1/6"], "1/2", 1),
    ("kinetic_energy", [2, 10], "100 J", 3),
    ("rectangle_area", [3, 2], "6 m²", 1),
    ("ohm_law", [2000, "3/1000"], "6 V", 1),
])
def test_trace_all_domains(language, domain, operands, answer, count):
    proof = solve(domain, operands)
    original = copy.deepcopy(proof)
    trace = pedagogical_trace(domain, operands, proof, language)
    assert trace["language"] == language and trace["answer"] == answer
    assert len(trace["steps"]) == count and trace["method"]
    assert trace["external_validation"] is False
    for explanation, step in zip(trace["steps"], proof["steps"]):
        assert explanation["explanation"]
        assert explanation["calculation"].endswith(" = " + step["result"])
    assert proof == original


def test_tampered_proof_refused():
    proof = solve("linear_equation", [3, 2, 11])
    proof["steps"][0]["result"] = "100"
    assert pedagogical_trace("linear_equation", [3, 2, 11], proof, "fr") is None


def test_api_trace_on_old_and_extended_routes():
    client = TestClient(create_app())
    for q, lang, answer in (("Résous 3x + 2 = 11.", "fr", "3"),
                            ("What number x satisfies 7x - 11 = -32?", "en", "-3"),
                            ("A mass of 2000 g moves at 36 km/h. Calculate its kinetic energy.", "en", "100 J")):
        result = client.post("/question", json={"question": q, "language": lang}).json()
        assert result["status"] == "verified_calculation"
        assert result["pedagogical_trace"]["answer"] == answer
        assert result["pedagogical_trace"]["language"] == lang
        assert result["neural_used"] is False
    unsupported = client.post("/question", json={"question": "What is photosynthesis?"}).json()
    assert "pedagogical_trace" not in unsupported


def test_trace_rejects_unsupported_language():
    proof = solve("mean", [2, 4])
    assert pedagogical_trace("mean", [2, 4], proof, "es") is None
