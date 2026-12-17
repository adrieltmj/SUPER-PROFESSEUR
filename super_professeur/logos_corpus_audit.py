"""Recheck a private ATHENA bundle without importing any of its code."""
from collections import Counter, defaultdict
import hashlib
import itertools
import json
import re
import zipfile

from .athena_frontier_corpus import normalize
from .logos_archive import unique_object
from .logos_candidate import digest

PARTITIONS = ("train_candidate", "development", "reserved_family")


def pattern(prompt):
    return re.sub(r"\d+", "#", normalize(prompt))


def audit_rows(records, exam=()):
    ids, questions = set(), set()
    templates = defaultdict(Counter)
    totals = {k: dict(rows=0, tokens=0, supervised_tokens=0) for k in PARTITIONS}
    sequences = {k: hashlib.sha256() for k in PARTITIONS}
    for part, uid, prompt, answer, evidence in records:
        if part not in totals or not isinstance(uid, str) or not re.fullmatch("[0-9a-f]{64}", uid):
            raise ValueError("invalid record identity")
        if not all(isinstance(s, str) and 0 < len(s.strip()) <= 16000 for s in (prompt, answer)):
            raise ValueError("empty or oversized text")
        fingerprint = digest(normalize(prompt))
        if uid in ids or fingerprint in questions:
            raise ValueError("duplicate id or normalized question")
        ids.add(uid)
        questions.add(fingerprint)
        if len(ids) > 100000:
            raise ValueError("corpus too large")
        if (not isinstance(evidence, list) or len(evidence) != 5 or
                not all(isinstance(h, str) and re.fullmatch("[0-9a-f]{64}", h) for h in evidence[:3])
                or any(type(n) is not int for n in evidence[3:])
                or not 0 < evidence[4] < evidence[3] <= 2048):
            raise ValueError("invalid token commitments")
        row = totals[part]
        row["rows"] += 1
        row["tokens"] += evidence[3]
        row["supervised_tokens"] += evidence[4]
        sequences[part].update(f"{uid}:{evidence[1]}\n".encode())
        templates[part][pattern(prompt)] += 1
    for part in PARTITIONS:
        if not totals[part]["rows"]:
            raise ValueError("missing partition")
        totals[part]["sequence_commitment"] = sequences[part].hexdigest()
    overlaps = {}
    for a, b in itertools.combinations(PARTITIONS, 2):
        common = templates[a].keys() & templates[b].keys()
        overlaps[a + "/" + b] = {"templates": len(common),
            "rows_in_second": sum(templates[b][x] for x in common)}
    heldout = list(exam)
    return {"partitions": totals, "unique_prompts": len(questions),
            "numeric_template_overlap": overlaps, "external_exam_rows": len(heldout),
            "exact_exam_overlap": sum(digest(normalize(p)) in questions for p in heldout),
            "training_template_exam_overlap": sum(pattern(p) in templates["train_candidate"] for p in heldout),
            "retokenized": False, "rights_verified": False, "semantic_isolation_verified": False,
            "training_authorized": False, "status": "quarantined_for_review"}


def audit_bundle(path, official):
    with zipfile.ZipFile(path) as z:
        def read(name, limit):
            matches = [i for i in z.infolist() if i.filename == name]
            if len(matches) != 1 or matches[0].file_size > limit:
                raise ValueError("missing, duplicated or oversized member")
            return z.read(matches[0])

        raw = read("corpus.jsonl", 64_000_000)
        actual = hashlib.sha256(raw).hexdigest()
        if official.get("corpus_sha256") != actual:
            raise ValueError("corpus hash mismatch")
        exam = json.loads(read("bridge/suite.json", 4_000_000), object_pairs_hook=unique_object)
        report = audit_rows((json.loads(line) for line in raw.splitlines()), (x["prompt"] for x in exam))
    for name, stats in report["partitions"].items():
        previous = official["partitions"][name]
        if any(previous.get(k) != v for k, v in stats.items()):
            raise ValueError("partition mismatch")
    return dict(report, corpus_sha256=actual, stored_commitments_match=True)


def split_candidates(records, *, validation_percent=15, test_percent=15):
    """Keep connected groups of sources, families and similar templates together."""
    if (any(type(n) is not int or n < 1 for n in (validation_percent, test_percent))
            or validation_percent + test_percent >= 100):
        raise ValueError("invalid percentages")
    parent, keys, seen, hashes = {}, {}, set(), {}

    def root(k):
        while k != parent[k]:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    for row in records:
        if len(keys) >= 100000:
            raise ValueError("too many candidates")
        if row.get("rights") not in {"original", "public-domain", "licensed-approved"}:
            raise ValueError("unreviewed rights")
        for key in ("source", "family", "prompt", "answer", "id", "reviewer"):
            if not isinstance(row.get(key), str) or not 0 < len(row[key].strip()) <= 16000:
                raise ValueError("missing candidate metadata")
        uid = row["id"]
        exact = digest(normalize(row["prompt"]))
        if uid in keys or exact in seen:
            raise ValueError("duplicate candidate")
        seen.add(exact)
        group = [digest([k, normalize(row[k])]) for k in ("source", "family")]
        group.append(digest(["template", pattern(row["prompt"])]))
        for k in group:
            parent.setdefault(k, k)
        main = min(root(k) for k in group)
        for k in group:
            parent[root(k)] = main
        keys[uid] = group[0]
        hashes[uid] = digest(row)
    assignments = {}
    for uid, key in sorted(keys.items()):
        bin_id = int(root(key), 16) % 100
        assignments[uid] = ("test" if bin_id < test_percent else "validation"
                            if bin_id < test_percent + validation_percent else "train")
    if set(assignments.values()) != {"train", "validation", "test"}:
        raise ValueError("insufficient independent groups for three partitions")
    return {"splits": assignments, "records_sha256": digest(hashes),
            "assignment_sha256": digest(assignments), "training_authorized": False}
