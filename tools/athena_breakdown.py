"""Offline LOGOS V3 report. Run from the repository root with
python -m tools.athena_breakdown BENCHMARK.zip inference.json inference.json.sqlite head.json

Only aggregate counts leave the process. The receipt must be held independently.
Consistency checks cannot prove independent custody or scientific qualification.
"""
import argparse
from collections import defaultdict
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

from .athena_receipt import BENCH, pinned, require


def transitions(pairs):
    result = dict(gained=0, lost=0, both_correct=0, both_wrong=0)
    for before, after in pairs:
        require(type(before) is bool and type(after) is bool, "invalid score")
        if before == after:
            key = "both_correct" if before else "both_wrong"
        else:
            key = "gained" if after else "lost"
        result[key] += 1
    total = sum(result.values())
    require(total > 0, "empty group")
    return dict(result, count=total, base_correct=result["both_correct"] + result["lost"],
                adapted_correct=result["both_correct"] + result["gained"],
                delta_pp=round(100 * (result["gained"] - result["lost"]) / total, 3))


def breakdown(rows, outputs, grade):
    ids = {row["id"] for row in rows}
    require(len(ids) == len(rows) and ids, "invalid suite")
    answers = []
    for phase in ("base", "adapted"):
        entries = outputs[phase]
        index = {x["id"]: x["raw"] for x in entries}
        require(len(entries) == len(ids) and index.keys() == ids, "missing or duplicated output")
        answers.append(index)
    buckets = defaultdict(list)
    groups = defaultdict(dict)
    for row in rows:
        domain, lang = row["domain"], row["language"]
        group = groups[(domain, row["group"])]
        require(lang in ("fr", "en") and lang not in group, "invalid language pair")
        scores = [grade(a[row["id"]], row["expected"]) for a in answers]
        for metric in ("strict", "semantic"):
            pair = tuple(s[metric] for s in scores)
            for key in ("all", lang, domain, domain + "/" + lang):
                buckets[metric, key].append(pair)
        group[lang] = tuple(s["semantic"] for s in scores)
    complete = []
    for pair in groups.values():
        require(len(pair) == 2, "missing translation")
        complete.append(tuple(x and y for x, y in zip(pair["fr"], pair["en"])))
    result = {metric: {k: transitions(v) for (m, k), v in buckets.items() if m == metric}
              for metric in ("strict", "semantic")}
    result["both_languages_semantic"] = transitions(complete)
    result.update(qualification_pass=False, training_authorized=False)
    return result


def validate(report, state, suite_hash, revision, adapter, shards):
    for flag in ("inference_complete", "journal_complete", "integrity_pass", "anchor_verified"):
        require(report.get(flag) is True, "incomplete report")
    require(report.get("training_started") is False and report.get("qualification_pass") is False
            and "error" not in report, "unexpected claim or error")
    identity = report["journal_identity"]
    require(report["suite_sha256"] == identity["suite_sha256"] == suite_hash, "suite mismatch")
    require(report["runtime"] == identity["runtime"], "runtime mismatch")
    evidence = identity["model_evidence"]
    for key, value in (("revision", revision), ("adapter_sha256", adapter), ("base_hashes", shards)):
        require(report[key] == evidence[key] == value, "model mismatch")
    require(evidence.get("integrity_pass") is True and evidence.get("capsule_verified_here") is True,
            "unverified model")
    require(state["complete"] is True and state["anchor_verified"] is True
            and state["head"] == report["journal_head"], "journal mismatch")
    for phase in ("base", "adapted"):
        require(state["outputs"][phase] == report[phase + "_outputs"]
                and state["seconds"][phase] == report[phase + "_seconds"], "altered output or time")


def worker(report_path, database, anchor):
    import baseline
    import journal
    import logos_diagnostic as model

    raw = Path(report_path).read_bytes()
    report = json.loads(raw)
    rows = baseline.build()
    state = journal.recover(Path(database), report["journal_identity"], rows, Path(anchor))
    validate(report, state, baseline.sha(baseline.canonical(rows)), model.REV,
             model.ADAPTER_SHA, model.SHARDS)
    result = breakdown(rows, state["outputs"], baseline.grade)
    from .athena_diagnosis import diagnose
    diagnosis = diagnose(rows, state["outputs"], baseline.grade)
    total = result["semantic"]["all"]
    require(diagnosis["semantic_errors"] == total["lost"] + total["both_wrong"],
            "inconsistent diagnosis")
    result["diagnosis"] = diagnosis
    result["report_sha256"] = baseline.sha(raw)
    print(json.dumps(result, indent=2, allow_nan=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("benchmark", "report", "database", "anchor"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        with ZipFile(io.BytesIO(pinned(args.benchmark, BENCH))) as archive:
            for name in ("baseline.py", "journal.py", "anchor.py", "logos_diagnostic.py"):
                (root / name).write_bytes(archive.read("bridge/" + name))
        # Never import Python files supplied alongside a private report.
        code = ("import sys;sys.path[:0]=sys.argv[1:3];"
                "from tools.athena_breakdown import worker;worker(*sys.argv[3:])")
        subprocess.run([sys.executable, "-I", "-c", code, root, Path(__file__).resolve().parents[1],
                        args.report, args.database, args.anchor], check=True, timeout=120)


if __name__ == "__main__":
    main()
