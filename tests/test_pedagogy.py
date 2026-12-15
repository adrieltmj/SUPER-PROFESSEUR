import json
import pytest

from super_professeur.sapiens_curriculum import generate
from super_professeur.sapiens_pedagogy import tutor, assess_attempt, export


@pytest.fixture(scope="module")
def splits():
    return generate()


def test_all_training_cases(splits):
    by_id = {r["id"]: r for r in splits["train"]}
    for row in by_id.values():
        key = row["id"]
        hint = tutor(key, "hint")
        assert hint["language"] == row["language"]
        assert "answer" not in hint and "calculation" not in hint
        solution = tutor(key, "explain")
        assert solution["answer"] == row["expected"]
        assert solution["calculation"].endswith(" = " + row["expected"])
        practice = tutor(key, "practice")
        other = by_id[practice["practice_id"]]
        assert other["id"] != key
        assert other["family"] == row["family"]
        assert other["language"] == row["language"]
        assert other["expected"] != row["expected"]
        assert "answer" not in practice and "calculation" not in practice
        result = assess_attempt(key, row["expected"])
        assert result["correct"] and not result["mastery_certified"]
        assert not result["method_assessed"]
        assert not assess_attempt(key, "-999")["correct"]


@pytest.mark.parametrize("split", ["validation", "transfer"])
def test_holdout_isolation(splits, split):
    key = splits[split][0]["id"]
    with pytest.raises(ValueError):
        tutor(key, "explain")
    with pytest.raises(ValueError):
        assess_attempt(key, "1")


@pytest.mark.parametrize("answer", ["", "1/0", "hello", "1"*65, None])
def test_invalid_answer(splits, answer):
    with pytest.raises(ValueError):
        assess_attempt(splits["train"][0]["id"], answer)


def test_invalid_mode_and_id(splits):
    with pytest.raises(ValueError):
        tutor(splits["train"][0]["id"], "unknown")
    with pytest.raises(ValueError):
        tutor("x"*64, "hint")


def test_export_reproducible_and_training_only(splits, tmp_path):
    a = export(tmp_path / "a")
    b = export(tmp_path / "b")
    assert a == b and a["examples"] == 576
    assert not a["training_performed"] and not a["automatic_promotion"]
    p = tmp_path / "a" / "pedagogy_train.jsonl"
    assert p.read_bytes() == (tmp_path / "b" / p.name).read_bytes()
    items = [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines()]
    assert {r["source_id"] for r in items} == {r["id"] for r in splits["train"]}
    for r in items:
        target = json.loads(r["completion"])
        if r["mode"] != "explain":
            assert "answer" not in target and "calculation" not in target
