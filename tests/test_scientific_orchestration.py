"""Phase 01, L002-L004. All external sources use in-memory responses."""
import io
from unittest.mock import Mock

import pytest

from super_professeur import prometheus_research_foundation as literature
from super_professeur import scientific_orchestration as plans
from super_professeur.scientific_tool_registry import catalog, execute


@pytest.mark.parametrize("spec", catalog(), ids=lambda s: s["ident"])
def test_invalid_call(spec):
    with pytest.raises(ValueError, match="invalid tool arguments"):
        execute(spec["ident"], {"unexpected": True}, allow_network=True)


def test_crossref_fixture(monkeypatch):
    opener = Mock()
    opener.open.return_value = io.BytesIO(
        b'{"message":{"items":[{"DOI":"10.1234/ABC","title":["Example"]}]}}'
    )
    monkeypatch.setattr(literature, "build_opener", lambda *_: opener)
    result = execute("prometheus.search", {"query": "test"}, allow_network=True)["result"]
    assert result[0]["doi"] == "10.1234/abc"
    assert not result[0]["scientific_claim_verified"]


def test_literature_review():
    claims = [{"doi": "10.1234/a", "stance": "supports", "excerpt": "A"},
              {"doi": "10.1234/b", "stance": "contradicts", "excerpt": "B"}]
    assert execute("veritas.compare", {"claims": claims})["result"]["conflict_detected"]
    args = {"question": "Consistent?", "publications": claims, "evidence": claims}
    report = execute("prometheus.plan", args)["result"]
    assert report["status"] == "draft_research_plan"
    assert not report["automatic_experiment_authorized"]


def step(name, *deps, tolerance=0):
    return {"id": str(name), "tool": "veritas.observations", "depends_on": list(deps),
            "arguments": {"coefficients": [1, 2],
                          "observations": [{"x": 1, "y": 3, "tolerance": tolerance}]}}


@pytest.mark.parametrize("size", [1, 12])
def test_limits(size):
    steps = [step(i) for i in range(size)]
    report = plans.execute_plan(steps, allow_execution=True)
    assert report["step_count"] == len(report["journal"]) == size
    assert report["status"] == "execution_complete"
    assert all(r["attempts"][0]["receipt"]["result"]["passed"] == 1
               for r in report["journal"])
    assert not report["network_authorized"] and not report["training_authorized"]
    assert report["independent_review_required"] and not report["scientific_claim_certified"]


@pytest.mark.parametrize("steps", [
    [], [step(i) for i in range(13)], [step("a"), step("a")],
    [step("a", "b"), step("b", "a")], [step("a"), step("b", "b")],
    [step("a"), step("b", "missing")], [step("a"), dict(step("b"), correction={})],
    [step("a"), dict(step("b"), tool=[])],
    *[[step("a"), dict(step("b"), tool=s["ident"], arguments={"query": "test"})]
      for s in catalog() if s["network"]],
])
def test_rejection_before_execution(monkeypatch, steps):
    spy = Mock()
    monkeypatch.setattr(plans, "execute", spy)
    with pytest.raises(ValueError):
        plans.execute_plan(steps, allow_execution=True)
    spy.assert_not_called()


@pytest.mark.parametrize("permission", [False, 1, "true", None])
def test_permission(monkeypatch, permission):
    spy = Mock()
    monkeypatch.setattr(plans, "execute", spy)
    with pytest.raises(PermissionError):
        plans.execute_plan([step("x")], allow_execution=permission)
    spy.assert_not_called()


def test_correction_failure_cascade_and_integrity():
    bad = step("a", tolerance=-1)
    steps = [bad, step("b", "a"), step("c", "b"), step("d")]
    report = plans.execute_plan(steps, allow_execution=True)
    assert report["status"] == "execution_incomplete"
    rows = plans.summarize_report(report)["steps"]
    assert [r["status"] for r in rows] == [
        "failed", "dependency_blocked", "dependency_blocked", "executed"]
    assert [r["attempt_count"] for r in rows] == [1, 0, 0, 1]
    bad["correction"] = step("a")["arguments"]
    fixed = plans.execute_plan(steps, allow_execution=True)
    assert fixed["status"] == "execution_complete"
    assert report["plan_sha256"] != fixed["plan_sha256"]
    attempts = fixed["journal"][0]["attempts"]
    assert len(attempts) == 2 and attempts[0]["error"] == "ValueError"
    assert attempts[0]["input_sha256"] != attempts[1]["receipt"]["input_sha256"]
    assert plans.summarize_report(fixed)["steps"][0]["attempt_count"] == 2
    attempts[1]["receipt"]["result"]["passed"] = 0
    with pytest.raises(ValueError, match="integrity"):
        plans.summarize_report(fixed)


def test_roadmap_matches_engine_contracts():
    import re
    from pathlib import Path
    from super_professeur.contracts import ENGINES, validate_registry

    validate_registry()
    docs = Path(__file__).resolve().parents[1] / "docs"
    roadmap = (docs / "ROADMAP.md").read_text(encoding="utf-8")
    matrix = (docs / "PHASE_01_MATRIX.md").read_text(encoding="utf-8")
    targets = set(re.findall(r"\*\*(L\d{3})\*\*", roadmap))
    assert len(targets) == 100
    expected = {}
    for engine in ENGINES:
        line = next(s for s in roadmap.splitlines() if s.startswith(engine.name + " : "))
        topics = line.split(" : ", 1)[1].removesuffix(".").split(", ")
        assert len(topics) == 10
        for index, topic in enumerate(topics, 1):
            expected[engine.name, f"{index}. {topic}"] = engine.status
    assert len(expected) == 150
    for line in matrix.splitlines():
        if line.startswith("| ") and not line.startswith("| Programme "):
            name, status, topic, target, proof = line.strip("| ").split(" | ")
            assert expected.pop((name, topic)) == status
            assert target in targets
            if proof.startswith("["):
                assert (docs / proof.split("](")[1].rstrip(")")).is_file()
    assert not expected
