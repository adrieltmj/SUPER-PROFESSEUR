"""Operator-run blind prompt evaluation with separate frozen answer key.

Hash commitments establish file integrity, not evaluator independence.
No training, release, or general intelligence certification.
"""
import argparse
import asyncio
import hashlib
import json
import re
from fractions import Fraction
from pathlib import Path
from .contracts import ModelRequest
from .providers import ProviderError

DOMAINS = ("math", "logic", "science", "pedagogy", "uncertainty")
MAX_CASES = 100
MIN_PER_DOMAIN = 5
BUDGET = 128

def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()).hexdigest()

def bounded(s, limit):
    return isinstance(s, str) and 0 < len(s.strip()) <= limit and len(s) <= limit

def check_prompts(prompts):
    if not isinstance(prompts, list) or not 1 <= len(prompts) <= MAX_CASES:
        raise ValueError("Invalid suite size")
    ids, texts = set(), set()
    for case in prompts:
        if not isinstance(case, dict) or set(case) != {"id", "domain", "prompt"}:
            raise ValueError("Invalid prompt envelope")
        i, d, p = case["id"], case["domain"], case["prompt"]
        if not bounded(i, 80) or not isinstance(d, str) or d not in DOMAINS or not bounded(p, 2000):
            raise ValueError("Invalid prompt fields")
        normalized = " ".join(p.split()).casefold()
        if i in ids or normalized in texts:
            raise ValueError("Duplicate ID or prompt")
        ids.add(i)
        texts.add(normalized)
    return ids

def check_key(prompts, key):
    ids = check_prompts(prompts)
    if not isinstance(key, dict) or set(key) != ids:
        raise ValueError("Answer key does not match prompts")
    for item in key.values():
        if not isinstance(item, dict) or set(item) != {"kind", "expected", "critical"}:
            raise ValueError("Invalid answer key")
        if item["kind"] not in ("exact", "rational") or not bounded(item["expected"], 256) or type(item["critical"]) is not bool:
            raise ValueError("Invalid answer specification")
        if item["kind"] == "rational":
            number(item["expected"])

def number(s):
    if not isinstance(s, str) or len(s) > 128 or not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]+)?|[0-9]+/[0-9]+)", s.strip()):
        raise ValueError("Invalid rational")
    try:
        return Fraction(s.strip())
    except (ZeroDivisionError, ValueError) as exc:
        raise ValueError("Invalid rational") from exc

def correct(text, item):
    if item["kind"] == "exact":
        return text.strip() == item["expected"].strip()
    try:
        return number(text) == number(item["expected"])
    except ValueError:
        return False

def validate_hash(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError("Expected SHA-256 commitment")

async def collect(model, prompts, key_sha256, model_identity):
    check_prompts(prompts)
    validate_hash(key_sha256)
    if not bounded(model_identity, 300):
        raise ValueError("Invalid model identity")
    records = []
    for case in prompts:
        try:
            r = await model.generate(ModelRequest(case["prompt"], BUDGET))
            if r.provider != model_identity or not bounded(r.text, 8192):
                raise ValueError("Unexpected provider or response")
            text, completed = r.text, True
        except ProviderError:
            text, completed = "", False
        records.append({"id": case["id"], "output": text, "completed": completed})
    return {"prompts_sha256": digest(prompts), "key_sha256": key_sha256,
            "model_identity": model_identity, "budget": BUDGET, "records": records}

def grade(prompts, key, report, expected_identity, frozen_key_sha256):
    check_key(prompts, key)
    validate_hash(frozen_key_sha256)
    if digest(key) != frozen_key_sha256:
        raise ValueError("Key commitment mismatch")
    if not bounded(expected_identity, 300) or not isinstance(report, dict):
        raise ValueError("Invalid report identity")
    if (report.get("prompts_sha256") != digest(prompts)
        or report.get("key_sha256") != frozen_key_sha256
        or report.get("model_identity") != expected_identity
        or report.get("budget") != BUDGET):
        raise ValueError("Report commitment mismatch")
    records = report.get("records")
    if not isinstance(records, list) or len(records) != len(prompts):
        raise ValueError("Incomplete report")
    domains = {d: {"correct": 0, "total": 0, "completed": 0} for d in DOMAINS}
    critical_total = critical_failures = 0
    results = []
    for case, row in zip(prompts, records):
        if not isinstance(row, dict) or set(row) != {"id", "output", "completed"} or row["id"] != case["id"]:
            raise ValueError("Wrong record order or identity")
        output, completed = row["output"], row["completed"]
        if type(completed) is not bool or not isinstance(output, str) or len(output) > 8192 or (completed and not output.strip()) or (not completed and output):
            raise ValueError("Invalid observation")
        item = key[case["id"]]
        passed = completed and correct(output, item)
        d = domains[case["domain"]]
        d["total"] += 1
        d["completed"] += int(completed)
        d["correct"] += int(passed)
        critical_total += int(item["critical"])
        critical_failures += int(item["critical"] and not passed)
        results.append({"id": case["id"], "correct": passed, "completed": completed})
    checks = {"domain_coverage": all(d["total"] >= MIN_PER_DOMAIN for d in domains.values()),
              "domain_accuracy_80_percent": all(d["total"] > 0 and 5*d["correct"] >= 4*d["total"] for d in domains.values()),
              "all_calls_complete": all(d["completed"] == d["total"] for d in domains.values()),
              "critical_cases_present": critical_total >= 3,
              "no_critical_failures": critical_failures == 0}
    return {"model_identity": expected_identity, "prompts_sha256": digest(prompts),
            "key_sha256": frozen_key_sha256, "domains": domains, "checks": checks,
            "critical_total": critical_total, "critical_failures": critical_failures,
            "records": results, "objective_thresholds_met": all(checks.values()),
            "independent_provenance_verified": False, "inference_authenticated": False,
            "educational_effectiveness_verified": False, "automatic_promotion": False}

def read(path):
    if path.stat().st_size > 2_000_000:
        raise ValueError("Input exceeds size limit")
    return json.loads(path.read_text(encoding="utf-8"))

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--prompts", type=Path, required=True)
    p.add_argument("--key-sha256", required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--revision", required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--allow-download", action="store_true")
    p.add_argument("--grade-report", type=Path)
    p.add_argument("--key", type=Path)
    a = p.parse_args()
    prompts = read(a.prompts)
    check_prompts(prompts)
    validate_hash(a.key_sha256)
    identity = a.model + "@" + a.revision
    if a.grade_report:
        if not a.key:
            p.error("Separate answer key required for grading")
        result = grade(prompts, read(a.key), read(a.grade_report), identity, a.key_sha256)
    else:
        if a.key:
            p.error("Answer key must not be provided during collection")
        from .sapiens_cpu import CPUModel
        result = asyncio.run(collect(CPUModel(a.model, a.revision, a.allow_download),
                                     prompts, a.key_sha256, identity))
    with a.output.open("x", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    return 0 if not a.grade_report or result["objective_thresholds_met"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
