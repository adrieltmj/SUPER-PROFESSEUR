import asyncio
import copy
import pytest
from super_professeur.contracts import ModelResponse
from super_professeur.sapiens_curriculum import generate
from super_professeur.sapiens_independent_eval import freeze, infer, grade, compare, numeric


@pytest.fixture
def benchmark():
    # Synthetic unit-test fixture only, not independent evaluation evidence.
    cases = [{"id": str(i), "question": "Test fixture question " + str(i),
              "language": ("fr", "en")[i % 2],
              "domain": ("arithmetic", "algebra", "measurement")[i % 3]}
             for i in range(60)]
    refs = {c["id"]: "731" for c in cases}
    return cases, refs, freeze(cases, refs)


def report(cases, manifest, wrong=()):
    return {"cases_sha256": manifest["cases_sha256"],
            "records": [{"id": c["id"], "completed": True,
                         "output": "0" if i in wrong else "731"}
                        for i, c in enumerate(cases)]}


def test_blind_provider(benchmark):
    cases, refs, manifest = benchmark
    class Fake:
        async def generate(self, request):
            assert "731" not in request.instruction
            assert request.max_output_tokens == 64
            return ModelResponse("731", "fixture")
    out = asyncio.run(infer(Fake(), cases, manifest))
    assert grade(cases, refs, manifest, out)["correct"] == 60


def test_pass_does_not_qualify_release(benchmark):
    cases, refs, manifest = benchmark
    result = compare(cases, refs, manifest, report(cases, manifest, range(20)),
                     report(cases, manifest))
    assert result["numeric_pilot_passed"]
    assert not result["release_permitted"]
    assert not result["independent_review_confirmed"]


def test_regression_blocks(benchmark):
    cases, refs, manifest = benchmark
    result = compare(cases, refs, manifest, report(cases, manifest, range(20)),
                     report(cases, manifest, [30]))
    assert result["regressions"] == 1 and not result["numeric_pilot_passed"]


def test_group_threshold_blocks(benchmark):
    cases, refs, manifest = benchmark
    result = compare(cases, refs, manifest, report(cases, manifest, range(60)),
                     report(cases, manifest, [0, 3, 6, 9, 12]))
    assert result["checks"]["overall_at_least_85_percent"]
    assert not result["checks"]["each_stratum_at_least_80_percent"]


@pytest.mark.parametrize("kind", ["case", "reference", "duplicate", "flag", "missing"])
def test_tampering_rejected(benchmark, kind):
    cases, refs, manifest = benchmark
    out = report(cases, manifest)
    if kind == "case":
        cases[0]["question"] += " changed"
    elif kind == "reference":
        refs["0"] = "1"
    elif kind == "duplicate":
        out["records"][0] = out["records"][1]
    elif kind == "flag":
        out["records"][0]["correct"] = True
    else:
        out["records"].pop()
    with pytest.raises(ValueError):
        grade(cases, refs, manifest, out)


def test_overlap_rejected(benchmark):
    cases, refs, _ = benchmark
    cases[0]["question"] = generate()["train"][0]["question"].upper()
    with pytest.raises(ValueError):
        freeze(cases, refs)


@pytest.mark.parametrize("value", ["1e999999999", "1/0", "1"*65, "NaN", "answer 1"])
def test_bounded_numeric(value):
    assert numeric(value) is None


def test_transport_failure_blocks(benchmark):
    cases, refs, manifest = benchmark
    after = report(cases, manifest)
    after["records"][0].update(completed=False, output="")
    result = compare(cases, refs, manifest, report(cases, manifest, range(60)), after)
    assert not result["checks"]["all_completed"]


def test_frozen_preflight(benchmark):
    cases, _, manifest = benchmark
    cases[0]["question"] += " modified"
    with pytest.raises(ValueError):
        asyncio.run(infer(None, cases, manifest))
