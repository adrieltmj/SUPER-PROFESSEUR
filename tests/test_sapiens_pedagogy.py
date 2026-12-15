import pytest
from fastapi.testclient import TestClient
from super_professeur.sapiens_pedagogy import guided
from super_professeur.main import create_app
from super_professeur.config import Settings

def attempt(answer):
    return {"action": "attempt", "answer": answer}

def test_start_does_not_reveal():
    r = guided("math-equations", [])
    assert r["phase"] == "practice" and r["revealed_solution"] is None
    assert not r["mastery_certified"] and not r["neural_alignment_validated"]

def test_hint_and_transfer():
    history = [attempt("9"), {"action": "hint"}, attempt("4")]
    r = guided("math-equations", history)
    assert r["phase"] == "transfer" and r["practice_result"] == "correct_after_practice"
    assert r["question"] and r["revealed_solution"] is None
    r = guided("math-equations", history + [attempt("7")])
    assert r["phase"] == "complete" and r["independent_transfer_observed"]
    assert not r["mastery_certified"]

def test_reveal_is_not_independent():
    r = guided("physics-speed", [{"action": "reveal"}, {"action": "reveal"}])
    assert r["phase"] == "complete" and not r["independent_transfer_observed"]

def test_transfer_hint_disqualifies_unassisted():
    r = guided("python-variables", [attempt("5"), {"action": "hint"}, attempt("4")])
    assert not r["independent_transfer_observed"]

@pytest.mark.parametrize("events", [
    [{"action": "execute"}], [attempt("x"*65)], [{"action": "hint", "answer": "x"}],
    [{"action": "hint"}]*3, [attempt("4"), attempt("7"), attempt("7")],
    [attempt("1")]*13, [{"action": "attempt", "answer": 4}],
])
def test_invalid_history(events):
    with pytest.raises(ValueError):
        guided("math-equations", events)

def test_unknown_lesson():
    with pytest.raises(ValueError):
        guided("unknown", [])

def test_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"pedagogy.sqlite3")))) as c:
        data = {"lesson_id": "math-equations", "events": []}
        url = "/v1/sapiens/pedagogy/guided"
        assert c.post(url, json=data).status_code == 401
        p = {"username": "student", "password": "long-test-password"}
        c.post("/auth/register", json=p)
        h = {"Authorization": "Bearer "+c.post("/auth/login", json=p).json()["access_token"]}
        r = c.post(url, headers=h, json=data)
        assert r.status_code == 200 and r.json()["phase"] == "practice"
        assert c.post(url, headers=h, json={**data, "lesson_id":"unknown"}).status_code == 422
