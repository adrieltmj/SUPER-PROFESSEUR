"""Offline audit of frozen private inputs. No extraction, model or network.

Usage: python tools/athena_receipt.py BENCHMARK_0911.zip CPU_REPORT.json STAGING_0912.zip
The original archives and receipt must be byte-identical. A match establishes
consistency with the reviewed snapshot, not independent tokenizer execution,
scientific validation, benchmark success or permission to train.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import io
import json
from pathlib import Path
import re
import unicodedata
from zipfile import BadZipFile, ZipFile

BENCH = "a1bcf5c8ca4aad7aa71991c56490896339635c3e5b9b31186da6b76e04cbd12a"
CPU = "328482036f48e8418510bf3f67f55c21055d8be99d1be128610d045329f86a8c"
STAGE = "442f5c57d7e34a55cfaab04991c7be5d6feb8025a3605719853c6632d5c8751f"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def pinned(path, digest):
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == digest, "snapshot mismatch")
    return raw


def partitions(raw):
    counts = defaultdict(Counter)
    commitments = defaultdict(hashlib.sha256)
    seen = set()
    for line in raw.splitlines():
        part, uid, _, _, (_, sequence, _, tokens, supervised) = json.loads(line)
        require(uid not in seen, "duplicate corpus id")
        seen.add(uid)
        counts[part].update(rows=1, matched=1, tokens=tokens, supervised_tokens=supervised)
        commitments[part].update(f"{uid}:{sequence}\n".encode())
    return {k: dict(v, sequence_commitment=commitments[k].hexdigest())
            for k, v in counts.items()}


def verify_report(raw, report):
    require(report["comparison_pass"] is True and report["official_backend_verified"] is True
            and report["mismatches"] == [], "incomplete comparison")
    for key in ("training_authorized", "training_executed", "qualification_pass"):
        require(report[key] is False, "unexpected permission or claim")
    require(hashlib.sha256(raw).hexdigest() == report["corpus_sha256"], "wrong corpus")
    stats = partitions(raw)
    require(stats == report["partitions"], "partition mismatch")
    return sum(p["rows"] for p in stats.values())


def shape(text):
    text = unicodedata.normalize("NFKC", text).casefold().replace("’", "'")
    return re.sub(r"\d+(?:[.,]\d+)?", "#", " ".join(text.split()))


def check_suite(rows, excluded):
    groups = defaultdict(dict)
    ids = set()
    prompts = set()
    for row in rows:
        lang = row["language"]
        group = groups[row["group"]]
        require(row["partition"] == "baseline_only", "wrong partition")
        require(row["id"] not in ids and row["prompt"] not in prompts, "duplicate case")
        require(shape(row["prompt"]) not in excluded, "template overlap")
        require(lang in ("fr", "en") and lang not in group, "language mismatch")
        ids.add(row["id"])
        prompts.add(row["prompt"])
        group[lang] = [row[k] for k in ("family", "domain", "parameters", "expected")]
    for pair in groups.values():
        require(len(pair) == 2 and pair["fr"] == pair["en"], "unpaired case")
    domains = Counter(r["domain"] for r in rows)
    require(len(domains) == 8 and set(domains.values()) == {24}, "domain imbalance")
    return len(groups)


def audit(benchmark, receipt, staging):
    report = json.loads(pinned(receipt, CPU))
    with ZipFile(io.BytesIO(pinned(benchmark, BENCH))) as archive:
        raw = archive.read("corpus.jsonl")
        suite = json.loads(archive.read("bridge/suite.json"))
    count = verify_report(raw, report)
    excluded = {shape(json.loads(line)[2]) for line in raw.splitlines()}
    with ZipFile(io.BytesIO(pinned(staging, STAGE))) as archive:
        cards = list(map(json.loads, archive.read("quarantine.jsonl").splitlines()))
    for card in cards:
        require(card["training_authorized"] is False and card["status"] == "quarantined",
                "quarantine violation")
        question = shape(card["messages"][0]["content"])
        require(question not in excluded, "documentary overlap")
        excluded.add(question)
    pairs = check_suite(suite, excluded)
    return dict(receipt_consistent=True, corpus_rows=count, quarantined=len(cards),
                bilingual_pairs=pairs, planned_generations=2 * len(suite),
                benchmark_executed=False, training_authorized=False, qualification_pass=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("benchmark", "receipt", "staging"):
        parser.add_argument(name, type=Path)
    try:
        print(json.dumps(audit(**vars(parser.parse_args())), indent=2))
    except (OSError, BadZipFile, ValueError, KeyError) as error:
        parser.exit(2, f"Audit blocked: {error}\n")
