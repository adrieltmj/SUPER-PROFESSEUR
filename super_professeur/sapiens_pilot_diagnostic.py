"""Read-only diagnostic of a pinned SAPIENS LoRA pilot report.

Evaluation examples are never exported for training. Exposed splits must
not be reused as untouched qualification evidence.
"""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from .sapiens_curriculum import generate
from .sapiens_training import MODEL, REVISION, CORPUS, audit_report, compare

MAX_BYTES = 4 * 1024 * 1024


def category(record):
    if not record["completed"]:
        return "provider_failure"
    if record["correct"]:
        return "correct"
    if record["candidate"]:
        return "wrong_candidate"
    return "invalid_plan"


def diagnose(report):
    if not isinstance(report, dict) or (
        report.get("model"), report.get("revision"), report.get("corpus_sha256")
    ) != (MODEL, REVISION, CORPUS):
        raise ValueError("Wrong pilot identity")
    splits = generate()
    before, after = report["before"], report["after"]
    groups = {}
    for split in ("validation", "transfer"):
        rows = splits[split]
        if not audit_report(before[split], rows) or not audit_report(after[split], rows):
            raise ValueError("Raw pilot report failed integrity checks")
        summary = defaultdict(lambda: {"before": Counter(), "after": Counter(),
                                       "gains": 0, "regressions": 0})
        for row, old, new in zip(rows, before[split]["records"], after[split]["records"]):
            for key in ("all", "family:" + row["family"], "language:" + row["language"]):
                group = summary[key]
                group["before"][category(old)] += 1
                group["after"][category(new)] += 1
                group["gains"] += int(not old["correct"] and new["correct"])
                group["regressions"] += int(old["correct"] and not new["correct"])
        groups[split] = {key: {**value, "before": dict(value["before"]),
                              "after": dict(value["after"])}
                         for key, value in sorted(summary.items())}
    return {"groups": groups, "quality": compare(before, after),
            "scope": "retrospective synthetic pilot; not independent evidence",
            "training_performed": False, "evaluation_targets_exported": False,
            "fresh_qualification_required": True, "release_permitted": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    with args.report.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        parser.error("Report exceeds limit")
    print(json.dumps(diagnose(json.loads(raw)), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
