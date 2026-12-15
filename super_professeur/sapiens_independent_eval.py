"""CH09: offline blinded arithmetic evaluation protocol.

A separately supplied, frozen set of cases and answers is required. This
module never trains, downloads, promotes or certifies general intelligence.
An independently curated dataset and external review are still necessary.
"""
import hashlib
import json
import re
from collections import Counter
from fractions import Fraction
from pathlib import Path
from .sapiens_curriculum import generate
from .contracts import ModelRequest
from .providers import ProviderError

MIN_CASES = 60
MAX_CASES = 240
MIN_PER_LANGUAGE = 20
MIN_PER_DOMAIN = 15
DOMAINS = {"arithmetic", "algebra", "measurement"}
LANGUAGES = {"fr", "en"}
MAX_BYTES = 1_000_000


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def read_json(path):
    path = Path(path)
    with path.open("rb") as f:
        raw = f.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("File too large")
    return json.loads(raw)


def numeric(text):
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= 64:
        return None
    text = text.strip().replace(",", ".")
    if not re.fullmatch(r"[+-]?[0-9]{1,30}(?:[./][0-9]{1,30})?", text):
        return None
    try:
        return Fraction(text)
    except (ValueError, ZeroDivisionError, OverflowError):
        return None


def normalize(text):
    return " ".join(text.casefold().split())


def freeze(cases, references):
    """Validate an externally supplied numeric benchmark and bind its content.

    Exact normalized overlap checks are only a partial contamination check.
    References stay outside the inference interface.
    """
    if not isinstance(cases, list) or not MIN_CASES <= len(cases) <= MAX_CASES:
        raise ValueError("Invalid case count")
    if not isinstance(references, dict):
        raise ValueError("References must map IDs to numeric strings")
    from .sapiens_curriculum_v2 import generate as generate_v2
    known = {normalize(r["question"]) for corpus in (generate(), generate_v2())
             for rows in corpus.values() for r in rows}
    ids, questions = set(), set()
    langs, domains = Counter(), Counter()
    for case in cases:
        if not isinstance(case, dict) or set(case) != {"id", "question", "language", "domain"}:
            raise ValueError("Invalid or answer-bearing case schema")
        key, question = case["id"], case["question"]
        if not isinstance(key, str) or not 1 <= len(key) <= 100 or key in ids:
            raise ValueError("Invalid or duplicate case ID")
        if not isinstance(question, str) or not 1 <= len(question.strip()) <= 2000:
            raise ValueError("Invalid question")
        q = normalize(question)
        if q in known or q in questions:
            raise ValueError("Exact dataset overlap or duplicate")
        if (not isinstance(case["language"], str) or not isinstance(case["domain"], str)
                or case["language"] not in LANGUAGES or case["domain"] not in DOMAINS):
            raise ValueError("Unsupported evaluation stratum")
        ids.add(key)
        questions.add(q)
        langs[case["language"]] += 1
        domains[case["domain"]] += 1
    if set(references) != ids or any(numeric(v) is None for v in references.values()):
        raise ValueError("Invalid reference coverage")
    if any(langs[k] < MIN_PER_LANGUAGE for k in LANGUAGES):
        raise ValueError("Insufficient language coverage")
    if any(domains[k] < MIN_PER_DOMAIN for k in DOMAINS):
        raise ValueError("Insufficient domain coverage")
    return {"protocol": "ch09-numeric-v1", "cases_sha256": digest(cases),
            "references_sha256": digest(references), "count": len(cases),
            "languages": dict(langs), "domains": dict(domains),
            "exact_overlap_checked": True, "semantic_overlap_checked": False}


async def infer(model, cases, manifest):
    """Question-only inference: no reference answers or training operations."""
    if not isinstance(cases, list) or not MIN_CASES <= len(cases) <= MAX_CASES:
        raise ValueError("Invalid case count")
    # Validate public metadata before any inference; dummy references never reach the model.
    if any(not isinstance(c, dict) or not isinstance(c.get("id"), str) for c in cases):
        raise ValueError("Invalid case ID")
    public = freeze(cases, {c["id"]: "0" for c in cases})
    if any(public[k] != manifest.get(k) for k in public if k != "references_sha256"):
        raise ValueError("Frozen cases mismatch")
    records = []
    for case in cases:
        if set(case) != {"id", "question", "language", "domain"}:
            raise ValueError("Invalid case schema")
        instruction = ("Réponds uniquement par le résultat numérique exact. "
                       if case["language"] == "fr" else
                       "Respond with only the exact numeric result. ")
        try:
            result = await model.generate(ModelRequest(instruction + case["question"], 64))
            if not isinstance(result.text, str) or len(result.text) > 4096:
                raise ProviderError("Invalid output")
            records.append({"id": case["id"], "completed": True, "output": result.text})
        except ProviderError:
            records.append({"id": case["id"], "completed": False, "output": ""})
    return {"cases_sha256": digest(cases), "records": records}


def grade(cases, references, manifest, report):
    """Recompute scores from raw predictions rather than trusting flags."""
    if freeze(cases, references) != manifest or report.get("cases_sha256") != manifest["cases_sha256"]:
        raise ValueError("Frozen benchmark mismatch")
    records = report.get("records")
    if not isinstance(records, list) or len(records) != len(cases):
        raise ValueError("Incomplete report")
    if [r.get("id") for r in records] != [c["id"] for c in cases]:
        raise ValueError("Missing, duplicated or reordered predictions")
    by_group = {k: {"total": 0, "correct": 0} for k in LANGUAGES | DOMAINS}
    outcomes = {}
    completed = 0
    invalid = 0
    for case, record in zip(cases, records):
        if set(record) != {"id", "completed", "output"} or type(record["completed"]) is not bool:
            raise ValueError("Invalid prediction record")
        output = record["output"]
        if not isinstance(output, str) or len(output) > 4096 or (not record["completed"] and output):
            raise ValueError("Invalid output")
        completed += int(record["completed"])
        value = numeric(output) if record["completed"] else None
        invalid += int(record["completed"] and value is None)
        correct = value is not None and value == numeric(references[case["id"]])
        outcomes[case["id"]] = correct
        for key in (case["language"], case["domain"]):
            by_group[key]["total"] += 1
            by_group[key]["correct"] += int(correct)
    return {"total": len(cases), "completed": completed, "invalid": invalid,
            "correct": sum(outcomes.values()), "outcomes": outcomes, "groups": by_group}


def compare(cases, references, manifest, baseline, candidate):
    before = grade(cases, references, manifest, baseline)
    after = grade(cases, references, manifest, candidate)
    n = len(cases)
    regressions = sum(before["outcomes"][k] and not after["outcomes"][k]
                      for k in before["outcomes"])
    checks = {
        "all_completed": before["completed"] == after["completed"] == n,
        "no_invalid_candidate_outputs": after["invalid"] == 0,
        "overall_at_least_85_percent": after["correct"] * 100 >= n * 85,
        "each_stratum_at_least_80_percent": all(
            g["correct"] * 100 >= g["total"] * 80 for g in after["groups"].values()),
        "no_case_regression": regressions == 0,
        "strict_gain": after["correct"] > before["correct"],
    }
    return {"baseline": before, "candidate": after, "regressions": regressions,
            "checks": checks, "numeric_pilot_passed": all(checks.values()),
            "independent_review_confirmed": False, "pedagogical_quality_certified": False,
            "general_intelligence_certified": False, "release_permitted": False,
            "automatic_promotion": False}
