import pytest
from super_professeur.sapiens_curriculum import generate
from super_professeur.sapiens_error_replay import prepare_replay, MAX_EXTRA

def report():
    rows = generate()["train"]
    return {"total": len(rows), "records": [
        {"id": r["id"], "completed": True, "output": r["chosen"]}
        for r in rows]}

def test_correct_cases_not_repeated():
    replay, info = prepare_replay(report())
    assert len(replay) == 192 and info["extra_examples"] == 0

def test_wrong_and_invalid_cases_replayed_from_canonical_targets():
    data = report()
    rows = generate()["train"]
    data["records"][0]["output"] = rows[0]["rejected"]
    data["records"][1]["output"] = "untrusted prose"
    data["records"][2]["completed"] = False
    replay, info = prepare_replay(data)
    assert info["categories"] == {"wrong_answer": 1, "invalid_plan": 1,
                                  "provider_failure": 1, "correct": 189}
    assert set(info["selected_ids"]) == {rows[0]["id"], rows[1]["id"]}
    assert all(r in rows for r in replay)
    assert len(replay) == 194 and info["evaluation_examples_used"] == 0

def test_bounded_and_deterministic():
    data = report()
    for r in data["records"]:
        r["output"] = "bad"
    replay, info = prepare_replay(data)
    data["records"].reverse()
    assert prepare_replay(data) == (replay, info)
    assert len(replay) == 192 + MAX_EXTRA
    assert len(set(info["selected_ids"])) == MAX_EXTRA
    assert len({(r["family"], r["language"]) for r in replay[192:]}) == 12

@pytest.mark.parametrize("kind", ["duplicate", "holdout", "missing", "oversized", "fake_bool"])
def test_rejects_untrusted_records(kind):
    data = report()
    if kind == "duplicate":
        data["records"][0]["id"] = data["records"][1]["id"]
    elif kind == "holdout":
        data["records"][0]["id"] = generate()["validation"][0]["id"]
    elif kind == "missing":
        data["records"].pop()
    elif kind == "oversized":
        data["records"][0]["output"] = "x" * 4097
    else:
        data["records"][0]["completed"] = 1
    with pytest.raises(ValueError):
        prepare_replay(data)

def test_does_not_trust_supplied_scores():
    data = report()
    data["records"][0].update(output="wrong", correct=True)
    _, info = prepare_replay(data)
    assert info["extra_examples"] == 1
