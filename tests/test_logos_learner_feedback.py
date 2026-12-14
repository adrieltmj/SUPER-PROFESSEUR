import pytest
from fastapi.testclient import TestClient
from super_professeur.logos_learner_feedback import feedback
from super_professeur.logos_omega_teaching_api import create_app, _bank

@pytest.mark.parametrize("lang", ["fr", "en"])
@pytest.mark.parametrize("domain,p,answer,kind", [
    ("linear_equation", [3,2,11], "13/3", "sign"),
    ("linear_equation", [3,2,11], "9", "coefficient"),
    ("mean", [2,4,6], "12", "sum_only"),
    ("fraction_addition", ["1/2","1/3"], "2/5", "fraction_parts"),
    ("kinetic_energy", [2,3], "18 J", "half"),
    ("kinetic_energy", [2,3], "3 J", "square"),
    ("rectangle_area", [3,5], "16 m²", "perimeter"),
    ("ohm_law", [12,3], "4 V", "voltage_division"),
])
def test_observable_pattern(lang, domain, p, answer, kind):
    r = feedback({"topic":domain,"language":lang,"parameters":p}, answer)
    assert r["kind"] == kind and r["hint"]
    assert r["reasoning_inferred"] is False
    assert set(r) == {"kind","hint","reasoning_inferred"}


def test_correct_precedes_coincident_error_pattern():
    assert feedback({"topic":"ohm_law","language":"en","parameters":[12,1]}, "12 V")["kind"] == "correct"
    assert feedback({"topic":"rectangle_area","language":"fr","parameters":[4,4]}, "16 m²")["kind"] == "correct"


def test_ambiguous_and_unknown_patterns():
    row={"topic":"linear_equation","language":"fr","parameters":[2,1,3]}
    assert feedback(row,"2")["kind"] == "ambiguous"
    assert feedback(row,"99")["kind"] == "unknown"


def test_format_without_guessing():
    row={"topic":"kinetic_energy","language":"en","parameters":[2,3]}
    assert feedback(row,"9")["kind"] == "format"
    assert feedback(row,"nonsense")["kind"] == "format"


def test_api_hint_does_not_reveal_solution():
    c=TestClient(create_app())
    row=next(r for r in _bank().values() if r["topic"]=="mean" and r["language"]=="en")
    result=c.post("/review",json={"lesson_id":row["id"],"answer":"not a number"}).json()
    assert result["adaptive_feedback"]["kind"]=="format"
    assert not result["solution_revealed"] and "expected" not in result and "worked_solution" not in result
    result=c.post("/review",json={"lesson_id":row["id"],"answer":row["expected"]}).json()
    assert result["correct"] and result["adaptive_feedback"]["kind"]=="correct"
    assert result["adaptive_feedback"]["hint"] is None
    result=c.post("/review",json={"lesson_id":row["id"],"answer":"not a number","reveal_solution":True}).json()
    assert result["solution_revealed"] and "worked_solution" in result
