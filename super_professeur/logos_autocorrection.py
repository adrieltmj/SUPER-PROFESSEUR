"""Scoped answer correction, not a neural weight update or proof of neural reasoning.

The question alone determines the symbolic answer. Neural text is untrusted;
never execute it, return it verbatim, or use it to choose operands.
"""
import re
from .logos_question_generalization import answer_question
from .logos_omega_reasoning import verify
from .logos_omega_foundation import parse, UNITS

PROTOCOL = "logos-autocorrection-v1"


def _single_neural_value(raw, domain):
    """Only a complete standalone claim can be confirmed by the live tool.

    Historical parse() intentionally extracts the last Answer: marker.
    Keep that metric intact, but never use it to hide preceding claims.
    Multi-line reasoning, conflicting labels, and unsupported formats are
    conservatively unverified; the symbolic replacement remains available.
    """
    if type(raw) is not str or len(raw) > 4096:
        return None
    text = raw.strip()
    if len(text.splitlines()) != 1 or any(ord(c) < 32 for c in text):
        return None
    label = r"(?:(?:Réponse|Answer)\s*:\s*)?"
    variable = r"(?:x\s*=\s*)?" if domain == "linear_equation" else ""
    number = r"[+-]?[0-9]{1,32}(?:/[0-9]{1,32}|[.,][0-9]{1,32})?"
    unit = UNITS.get(domain, "").strip()
    suffix = r"\s*" + re.escape(unit) if unit else ""
    match = re.fullmatch(label + variable + "(" + number + suffix + ")" + r"\.?", text, flags=re.IGNORECASE)
    if match is None:
        return None
    # Parse only the isolated claim; the historical reader sees no labels.
    return parse(match[1], domain)


def correct(question, neural_answer):
    """Return a canonical verified answer or abstain, even if neural text looks plausible.

    Classification requires a standalone claim before the frozen strict reader.
    A rejected format is not necessarily an error; it is marked unverified.
    No neural derivation is certified by matching a final value.
    """
    result = answer_question(question)
    common = {"protocol": PROTOCOL, "mode": "tool_assisted", "neural_reasoning_verified": False,
              "training_performed": False, "external_gate_passed": False, "automatic_promotion": False}
    if result["status"] != "answered":
        return {**common, "status": "abstained", "answer": None, "proof": None,
                "action": "unsupported_question"}
    domain = result["domain"]
    proof = result["proof"]
    if not verify(domain, result["operands"], proof):
        return {**common, "status": "abstained", "answer": None, "proof": None,
                "action": "verification_failed"}
    target = parse(proof["answer"], domain)
    if target is None:
        return {**common, "status": "abstained", "answer": None, "proof": None,
                "action": "verification_failed"}
    observed = _single_neural_value(neural_answer, domain)
    if observed is None:
        action = "replace_unverified"
    elif observed == target:
        action = "confirmed_final_value"
    else:
        action = "correct_wrong_value"
    return {**common, "status": "answered", "action": action, "answer": proof["answer"],
            "domain": domain, "language": result["language"], "proof": proof,
            "neural_value": str(observed) if observed is not None else None}


def evaluate_archived(rows, predictions):
    """Evaluate tool-assisted correction separately, never change archived neural scores.

    The input rows are evaluator-only records. The correction receives just the
    question and its archived neural text; reference answers are compared later.
    """
    from .logos_omega_data import recompute
    if not isinstance(rows, list) or not rows:
        raise ValueError("Expected nonempty evaluation rows")
    ids = {r["id"] for r in rows}
    if len(ids) != len(rows) or type(predictions) is not dict or set(predictions) != ids:
        raise ValueError("Exact prediction coverage required")
    if any(type(v) is not str or len(v) > 4096 for v in predictions.values()):
        raise ValueError("Invalid archived response")
    # Inference and grading are separate passes.
    outputs = {r["id"]: correct(r["prompt"], predictions[r["id"]]) for r in rows}
    cells = {}
    actions = {}
    for row in rows:
        result = outputs[row["id"]]
        domain = row["domain"]
        target = parse(recompute({"topic": domain, "parameters": row["parameters"]}), domain)
        if target is None:
            raise ValueError("Invalid reference")
        before = parse(predictions[row["id"]], domain) == target
        after = result["status"] == "answered" and parse(result["answer"], domain) == target
        cell = cells.setdefault(domain + ":" + row["language"],
                                {"total": 0, "neural_correct": 0, "assisted_correct": 0,
                                 "gained": 0, "lost": 0, "abstained": 0})
        cell["total"] += 1
        cell["neural_correct"] += int(before)
        cell["assisted_correct"] += int(after)
        cell["gained"] += int(after and not before)
        cell["lost"] += int(before and not after)
        cell["abstained"] += int(result["status"] == "abstained")
        actions[result["action"]] = actions.get(result["action"], 0) + 1
    totals = {k: sum(c[k] for c in cells.values()) for k in next(iter(cells.values()))}
    return {"protocol": PROTOCOL, "mode": "tool_assisted", "retrospective": True,
            "totals": totals, "cells": cells, "actions": actions,
            "retention": (totals["neural_correct"] - totals["lost"]) / totals["neural_correct"]
                         if totals["neural_correct"] else None,
            "neural_reasoning_verified": False, "training_performed": False,
            "external_gate_passed": False, "automatic_promotion": False}


def main():
    import argparse
    import json
    from pathlib import Path
    from .logos_omega_internal_diagnostic import diagnostic_rows, load_verified_result
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result", required=True, type=Path)
    parser.add_argument("--report-sha256", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    before, after = load_verified_result(args.result, args.report_sha256)
    rows = diagnostic_rows()
    report = {"protocol": PROTOCOL, "source_report_sha256": args.report_sha256,
              "base": evaluate_archived(rows, before), "candidate": evaluate_archived(rows, after),
              "external_gate_passed": False, "automatic_promotion": False}
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
