import pytest
from super_professeur import logos_omega_evaluation_summary as summary
from super_professeur.logos_omega_foundation import digest


@pytest.fixture(scope="module")
def known_report():
    return summary.evaluate_summary()


def test_known_checks_without_archive(known_report):
    r = known_report
    assert r["internal_development_checks_passed"]
    assert all(r["development"]["checks"].values())
    assert r["archive_status"] == "not_supplied"
    assert r["archived_replay"] is None and r["internal_replay_passed"] is None
    assert not r["internal_evaluation_complete"]
    assert "verified_archived_predictions_required" in r["blockers"]


def test_summary_integrity_and_no_promotion(known_report):
    r = dict(known_report)
    assert r.pop("summary_digest") == digest(r)
    assert not r["release_ready"] and not r["automatic_promotion"]
    assert not r["external_gate_passed"] and not r["new_neural_inference"] and not r["training_performed"]
    assert "independent_g7_exam_required" in r["blockers"]


@pytest.mark.parametrize("kwargs", [{"archive":"missing"}, {"report_sha256":"0"*64}])
def test_partial_archive_rejected(kwargs):
    with pytest.raises(ValueError, match="together"):
        summary.evaluate_summary(**kwargs)


def test_invalid_archive_not_accepted(monkeypatch, known_report):
    monkeypatch.setattr(summary, "_known_checks", lambda: known_report["development"])
    def reject(*args):
        raise ValueError("Invalid full diagnostic report")
    monkeypatch.setattr(summary, "load_verified_result", reject)
    with pytest.raises(ValueError, match="Invalid full diagnostic"):
        summary.evaluate_summary(archive="bad", report_sha256="0"*64)


@pytest.mark.parametrize("passed", [True, False])
def test_replay_gate_stays_internal(monkeypatch, known_report, passed):
    # Mock I/O and replay outcome only; real replay has its own regression tests.
    monkeypatch.setattr(summary, "_known_checks", lambda: known_report["development"])
    monkeypatch.setattr(summary, "load_verified_result", lambda *args: ({}, {}))
    monkeypatch.setattr(summary, "diagnostic_rows", lambda: [])
    monkeypatch.setattr(summary, "run_replay", lambda *args: {"internal_guard_passed":passed})
    r = summary.evaluate_summary(archive="fixture", report_sha256="0"*64)
    assert r["internal_evaluation_complete"] is passed
    assert r["internal_replay_passed"] is passed
    assert "verified_archived_predictions_required" not in r["blockers"]
    assert ("internal_retention_guard_failed" in r["blockers"]) is (not passed)
    assert not r["release_ready"] and not r["external_gate_passed"]


def test_development_failure_blocks(monkeypatch):
    monkeypatch.setattr(summary, "_known_checks", lambda: {"passed":False})
    r = summary.evaluate_summary()
    assert "known_development_checks_failed" in r["blockers"]
    assert not r["internal_evaluation_complete"]
