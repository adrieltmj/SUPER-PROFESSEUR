"""Consolidated internal evaluation; no independent certification or promotion."""
import argparse
import json
from pathlib import Path
from .logos_omega_foundation import digest
from .logos_omega_internal_diagnostic import diagnostic_rows, load_verified_result
from .logos_question_tool import diagnostic
from .logos_question_coverage import evaluate
from .logos_question_generalization import evaluate_regression
from .logos_omega_retention_guard import run_replay

PROTOCOL = "logos-omega-evaluation-summary-v1"


def _known_checks():
    original = diagnostic()
    v1 = evaluate()
    v2 = evaluate_regression()
    groups = v2["groups"]
    checks = {
        "known_diagnostic": original["cases"] == original["correct"] == original["answered"] == 120
            and len(original["cells"]) == 12
            and all(c["total"] == c["answered"] == c["correct"] == 10 for c in original["cells"].values()),
        "frozen_coverage_baseline": v1["valid_total"] == 24 and v1["valid_correct"] == 12
            and v1["groups"]["paraphrases"] == {"total": 12, "correct": 0, "wrong": 0, "abstained": 12},
        "v2_known_challenge": all(groups[n] == {"total": 12, "correct": 12, "wrong": 0, "abstained": 0}
            for n in ("supported", "known_paraphrases")),
        "v2_known_refusals": groups["refusals"] == {"total": 12, "abstained": 12},
    }
    return {"checks": checks, "passed": all(checks.values()), "v1_diagnostic": original,
            "v1_coverage": v1, "v2_coverage": v2, "development_only": True}


def evaluate_summary(*, archive=None, report_sha256=None):
    """Run known tests; optionally replay authenticated archived neural outputs.

    Never accept user-supplied summary scores in place of original predictions.
    Missing archives are explicit blockers, not fabricated zeroes or passes.
    """
    if (archive is None) != (report_sha256 is None):
        raise ValueError("Archive path and trusted report SHA-256 must be supplied together")
    known = _known_checks()
    replay = None
    if archive is not None:
        before, after = load_verified_result(archive, report_sha256)
        replay = run_replay(diagnostic_rows(), before, after)
    blockers = []
    if not known["passed"]:
        blockers.append("known_development_checks_failed")
    if replay is None:
        blockers.append("verified_archived_predictions_required")
    elif not replay["internal_guard_passed"]:
        blockers.append("internal_retention_guard_failed")
    # These are intentionally not inferred from internal scores.
    blockers.extend(["independent_g7_exam_required", "independent_pedagogical_review_required",
                     "private_external_backup_and_adaptation_evidence_required"])
    report = {
        "protocol": PROTOCOL, "mode": "internal_evaluation",
        "development": known, "archived_replay": replay,
        "archive_status": "not_supplied" if replay is None else "verified_and_replayed",
        "source_report_sha256": report_sha256,
        "internal_development_checks_passed": known["passed"],
        "internal_replay_passed": None if replay is None else replay["internal_guard_passed"],
        "internal_evaluation_complete": known["passed"] and replay is not None and replay["internal_guard_passed"],
        "blockers": blockers, "new_neural_inference": False, "training_performed": False,
        "external_gate_passed": False, "automatic_promotion": False,
        "release_ready": False,
    }
    return {**report, "summary_digest": digest(report)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result", type=Path)
    parser.add_argument("--report-sha256")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = evaluate_summary(archive=args.result, report_sha256=args.report_sha256)
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(json.dumps({k: report[k] for k in (
        "archive_status", "internal_development_checks_passed", "internal_replay_passed",
        "internal_evaluation_complete", "blockers", "summary_digest")}, indent=2))
    if not report["internal_evaluation_complete"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
