"""Bounded, training-only error replay. Never imports evaluation answers."""
from collections import Counter, defaultdict, deque
from .sapiens_curriculum import generate, digest
from .sapiens_training import CORPUS, score

MAX_EXTRA = 48
MAX_OUTPUT = 4096

def prepare_replay(report):
    """Recompute errors; use only pinned canonical training targets.

    Report is an observation, not authenticated evidence of model inference.
    No output text, validation/transfer target, or provider failure is replayed.
    """
    splits = generate()
    if digest(splits) != CORPUS:
        raise ValueError("Pinned corpus mismatch")
    rows = splits["train"]
    if not isinstance(report, dict) or type(report.get("total")) is not int or report["total"] != len(rows):
        raise ValueError("Wrong report size")
    records = report.get("records")
    if not isinstance(records, list) or len(records) != len(rows):
        raise ValueError("Incomplete training report")
    expected = {row["id"]: row for row in rows}
    seen = set()
    buckets = defaultdict(deque)
    counts = Counter()
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("Invalid record")
        key = record.get("id")
        if not isinstance(key, str) or key not in expected or key in seen:
            raise ValueError("Unknown or duplicate training ID")
        seen.add(key)
        row = expected[key]
        completed = record.get("completed")
        output = record.get("output")
        if type(completed) is not bool or not isinstance(output, str) or len(output) > MAX_OUTPUT:
            raise ValueError("Invalid observation")
        if not completed:
            counts["provider_failure"] += 1
            continue
        result = score(output, row)
        if result["correct"]:
            counts["correct"] += 1
            continue
        category = "wrong_answer" if result["candidate"] else "invalid_plan"
        counts[category] += 1
        buckets[(row["family"], row["language"])].append(key)
    # Canonical order: input record ordering cannot affect the selection.
    for k, values in buckets.items():
        buckets[k] = deque(sorted(values))
    chosen = []
    while len(chosen) < MAX_EXTRA:
        progressed = False
        for k in sorted(buckets):
            if buckets[k]:
                chosen.append(buckets[k].popleft())
                progressed = True
                if len(chosen) == MAX_EXTRA:
                    break
        if not progressed:
            break
    # Retain all original training examples; repeat each chosen error at most once.
    replay = rows + [expected[key] for key in chosen]
    manifest = {"corpus_sha256": CORPUS, "base_examples": len(rows),
                "extra_examples": len(chosen), "selected_ids": chosen,
                "categories": dict(counts), "replay_sha256": digest(replay),
                "evaluation_examples_used": 0, "automatic_promotion": False}
    return replay, manifest
