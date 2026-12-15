import pytest

from super_professeur.sapiens_curriculum import generate
from super_professeur.sapiens_error_learning import build_replay, MAX_REPLAY
from super_professeur.sapiens_training import score


@pytest.fixture(scope="module")
def rows():
    return generate()


def records(rows, field):
    return [{"id": r["id"], "completed": True, "output": r[field]}
            for r in rows]


def test_all_correct_no_replay(rows):
    train = rows["train"]
    result, report = build_replay(records(train, "chosen"), score)
    assert result == train
    assert report["diagnostic_counts"] == {"correct": 192}
    assert report["replay_examples"] == 0


def test_wrong_balanced_and_bounded(rows):
    train = rows["train"]
    diagnostic = records(train, "rejected")
    for r in diagnostic:
        r["correct"] = True  # Untrusted report flags must be ignored.
    result, report = build_replay(diagnostic, score)
    assert result[:192] == train
    assert len(result) == 192 + MAX_REPLAY
    assert report["diagnostic_counts"] == {"wrong_answer": 192}
    assert set(report["replay_by_group"].values()) == {4}
    assert len(report["replay_by_group"]) == 12
    assert all(score(r["chosen"], r)["correct"] for r in result)
    assert report["automatic_promotion"] is False
    assert build_replay(diagnostic, score) == (result, report)


def test_invalid_plan_and_transport_failure(rows):
    train = rows["train"]
    diagnostic = records(train, "chosen")
    diagnostic[0]["output"] = "unparseable prose"
    diagnostic[1]["completed"] = False
    result, report = build_replay(diagnostic, score)
    assert report["diagnostic_counts"] == {
        "correct": 190, "invalid_plan": 1, "transport_failure": 1}
    assert result[192:] == [train[0]]


@pytest.mark.parametrize("split", ["validation", "transfer"])
def test_holdout_rejected(rows, split):
    diagnostic = records(rows["train"], "chosen")
    diagnostic[0] = records(rows[split], "chosen")[0]
    with pytest.raises(ValueError):
        build_replay(diagnostic, score)


@pytest.mark.parametrize("case", ["missing", "duplicate", "order", "flag", "oversize"])
def test_invalid_diagnostics(rows, case):
    diagnostic = records(rows["train"], "chosen")
    if case == "missing":
        diagnostic.pop()
    elif case == "duplicate":
        diagnostic[0] = diagnostic[1]
    elif case == "order":
        diagnostic[0], diagnostic[1] = diagnostic[1], diagnostic[0]
    elif case == "flag":
        diagnostic[0]["completed"] = "false"
    else:
        diagnostic[0]["output"] = "x" * 20001
    with pytest.raises(ValueError):
        build_replay(diagnostic, score)
