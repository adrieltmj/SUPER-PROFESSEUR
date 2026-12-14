"""Internal paired retention guard; not G7 or a neural-learning claim."""
from .logos_omega_foundation import DOMAINS, LANGS, digest
from .logos_omega_data import recompute
from .logos_question_generalization import answer_question
from .logos_autocorrection import correct, evaluate_archived

PROTOCOL = "logos-retention-v1"
CELLS = {d + ":" + l for d in DOMAINS for l in LANGS}


def compare(rows, baseline, candidate):
    """Compare canonical tool answers by case, not just aggregate accuracy.

    Require exact case coverage, all twelve scoped cells, and canonical
    answers. A loss is blocking even if gains compensate in the same cell.
    The known regression suite is expected to be perfect, not merely 95%.
    """
    if type(rows) is not list or not rows:
        raise ValueError("Nonempty rows required")
    ids = {r["id"] for r in rows}
    if len(ids) != len(rows) or any(type(i) is not str or not i for i in ids):
        raise ValueError("Unique case identifiers required")
    for outputs in (baseline, candidate):
        if type(outputs) is not dict or set(outputs) != ids:
            raise ValueError("Exact case coverage required")
        if any(v is not None and (type(v) is not str or len(v) > 4096) for v in outputs.values()):
            raise ValueError("Invalid canonical answer")
    cells = {}
    losses = []
    for row in rows:
        domain, language, ident = row["domain"], row["language"], row["id"]
        key = domain + ":" + language
        if key not in CELLS:
            raise ValueError("Unsupported cell")
        target = recompute({"topic": domain, "parameters": row["parameters"]})
        b = baseline[ident] == target
        c = candidate[ident] == target
        stats = cells.setdefault(key, {"total": 0, "before": 0, "after": 0, "lost": 0,
                                       "gained": 0, "abstained": 0})
        for field, count in (("total", 1), ("before", int(b)), ("after", int(c)),
                             ("lost", int(b and not c)), ("gained", int(c and not b)),
                             ("abstained", int(candidate[ident] is None))):
            stats[field] += count
        if b and not c:
            losses.append(ident)
    if set(cells) != CELLS:
        raise ValueError("All twelve scoped cells required")
    totals = {k: sum(c[k] for c in cells.values()) for k in next(iter(cells.values()))}
    reasons = []
    if totals["before"] != totals["total"]:
        reasons.append("baseline_not_perfect")
    if totals["lost"]:
        reasons.append("previously_correct_cases_lost")
    if any(c["after"] < c["before"] for c in cells.values()):
        reasons.append("cell_regression")
    if totals["after"] != totals["total"]:
        reasons.append("incomplete_known_suite_accuracy")
    return {"protocol": PROTOCOL, "mode": "tool_assisted", "totals": totals, "cells": cells,
            "loss_ids": sorted(losses), "retention": (totals["before"] - totals["lost"]) / totals["before"]
                         if totals["before"] else None,
            "internal_guard_passed": not reasons, "blocking_reasons": reasons,
            "baseline_sha256": digest(baseline), "candidate_sha256": digest(candidate),
            "external_gate_passed": False, "automatic_promotion": False}


def run_replay(rows, before, after):
    """Keep original frozen neural score separate from canonical tool retention."""
    from .logos_omega_internal_diagnostic import diagnostic_rows, score
    if rows != diagnostic_rows():
        raise ValueError("Exact fixed internal diagnostic required")
    neural = score(before, after)
    baseline = {r["id"]: answer_question(r["prompt"])["answer"] for r in rows}
    results = {}
    for name, predictions in (("base", before), ("candidate", after)):
        outputs = {r["id"]: correct(r["prompt"], predictions[r["id"]])["answer"] for r in rows}
        results[name] = {"guard": compare(rows, baseline, outputs),
                         "assisted_replay": evaluate_archived(rows, predictions)}
    checks = all(x["guard"]["internal_guard_passed"] for x in results.values())
    return {"protocol": PROTOCOL, "mode": "internal_diagnostic", "retrospective": True,
            "neural_original": neural, "tool_assisted": results, "internal_guard_passed": checks,
            "neural_predictions_sha256": {"base": digest(before), "candidate": digest(after)},
            "external_gate_passed": False, "automatic_promotion": False}


def main():
    import argparse
    import json
    from pathlib import Path
    from .logos_omega_internal_diagnostic import diagnostic_rows, load_verified_result
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--result", type=Path, required=True)
    p.add_argument("--report-sha256", required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    before, after = load_verified_result(a.result, a.report_sha256)
    report = run_replay(diagnostic_rows(), before, after)
    report["source_report_sha256"] = a.report_sha256
    with a.output.open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(json.dumps(report, indent=2))
    if not report["internal_guard_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
