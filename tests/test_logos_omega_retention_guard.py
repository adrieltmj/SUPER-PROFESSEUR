import pytest
from super_professeur.logos_omega_retention_guard import compare, run_replay
from super_professeur.logos_omega_internal_diagnostic import diagnostic_rows
from super_professeur.logos_omega_data import recompute


@pytest.fixture(scope="module")
def fixture():
    rows = diagnostic_rows()
    canonical = {r["id"]: recompute({"topic": r["domain"], "parameters": r["parameters"]}) for r in rows}
    return rows, canonical


def test_perfect_known_suite(fixture):
    rows, canonical = fixture
    r = compare(rows, canonical, canonical)
    assert r["internal_guard_passed"] and r["retention"] == 1
    assert r["totals"] == {"total":120,"before":120,"after":120,"lost":0,"gained":0,"abstained":0}
    assert len(r["cells"]) == 12 and all(c["total"] == 10 for c in r["cells"].values())
    assert not r["external_gate_passed"] and not r["automatic_promotion"]


@pytest.mark.parametrize("bad", [None, "wrong", ""])
def test_one_loss_blocks(fixture,bad):
    rows, canonical = fixture
    after = dict(canonical)
    ident = rows[0]["id"]
    after[ident] = bad
    r = compare(rows, canonical, after)
    assert not r["internal_guard_passed"] and r["loss_ids"] == [ident]
    assert r["totals"]["lost"] == 1 and r["totals"]["after"] == 119
    assert "previously_correct_cases_lost" in r["blocking_reasons"]
    assert "cell_regression" in r["blocking_reasons"]


def test_gains_cannot_hide_losses(fixture):
    rows, canonical = fixture
    first = rows[0]
    second = next(r for r in rows[1:] if (r["domain"],r["language"]) == (first["domain"],first["language"]))
    baseline, after = dict(canonical), dict(canonical)
    baseline[first["id"]] = None
    after[second["id"]] = None
    report = compare(rows, baseline, after)
    assert report["totals"]["before"] == report["totals"]["after"] == 119
    assert report["totals"]["lost"] == report["totals"]["gained"] == 1
    assert not report["internal_guard_passed"]
    assert "previously_correct_cases_lost" in report["blocking_reasons"]
    assert "cell_regression" not in report["blocking_reasons"]


def test_zero_baseline_not_a_pass(fixture):
    rows, canonical = fixture
    r = compare(rows, dict.fromkeys(canonical), canonical)
    assert r["retention"] is None and not r["internal_guard_passed"]


@pytest.mark.parametrize("defect", ["missing", "extra", "duplicate", "type", "missing_cell"])
def test_invalid_coverage(fixture,defect):
    rows, canonical = fixture
    rows = list(rows)
    before, after = dict(canonical), dict(canonical)
    ident = rows[0]["id"]
    if defect == "missing":
        after.pop(ident)
    elif defect == "extra":
        after["extra"] = "3"
    elif defect == "duplicate":
        rows.append(rows[0])
    elif defect == "type":
        after[ident] = 3
    else:
        d,l = rows[0]["domain"],rows[0]["language"]
        rows = [r for r in rows if (r["domain"],r["language"]) != (d,l)]
        ids = {r["id"] for r in rows}
        before = {k:v for k,v in before.items() if k in ids}
        after = dict(before)
    with pytest.raises(ValueError):
        compare(rows,before,after)


def test_synthetic_replay_keeps_neural_scores(fixture):
    rows, canonical = fixture
    before = {r["id"]: canonical[r["id"]] if i % 2 == 0 else "" for i,r in enumerate(rows)}
    after = {r["id"]: canonical[r["id"]] if i % 3 == 0 else "" for i,r in enumerate(rows)}
    originals = (dict(before),dict(after))
    report = run_replay(rows,before,after)
    assert report["neural_original"]["before"] == 60
    assert report["neural_original"]["after"] == 40
    assert report["neural_original"]["lost"] == 40
    assert report["neural_original"]["gained"] == 20
    assert report["internal_guard_passed"]
    for name in ("base","candidate"):
        assert report["tool_assisted"][name]["guard"]["totals"]["after"] == 120
        assert report["tool_assisted"][name]["assisted_replay"]["retention"] == 1
    assert (before,after) == originals
    assert not report["external_gate_passed"]


def test_wrong_diagnostic_refused(fixture):
    rows, canonical = fixture
    with pytest.raises(ValueError,match="fixed internal"):
        run_replay(rows[:-1],canonical,canonical)
