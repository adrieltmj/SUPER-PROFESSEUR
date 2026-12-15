"""Ch07: bounded, opt-in error replay on the pinned synthetic training split."""
from collections import Counter, defaultdict

from .sapiens_curriculum import generate, validate

MAX_REPLAY = 48
MAX_PER_GROUP = 4
MAX_OUTPUT_CHARS = 20000


def build_replay(records, score):
    """Return original training rows plus independently checked corrections.

    Never ingest model-generated targets, validation or transfer records.
    Transport failures are counted but not used as learning examples.
    The scorer is the existing trusted arithmetic scorer, not a model judge.
    """
    splits = generate()
    manifest = validate(splits)
    rows = splits["train"]
    if not isinstance(records, list) or len(records) != len(rows):
        raise ValueError("Require a complete training-only diagnostic")
    if any(not isinstance(r, dict) for r in records):
        raise ValueError("Invalid diagnostic record")
    if [r.get("id") for r in records] != [r["id"] for r in rows]:
        raise ValueError("Diagnostic IDs/order do not match pinned train split")
    counts = Counter()
    groups = defaultdict(list)
    for row, record in zip(rows, records):
        if type(record.get("completed")) is not bool:
            raise ValueError("Invalid completion flag")
        if not record["completed"]:
            counts["transport_failure"] += 1
            continue
        output = record.get("output")
        if not isinstance(output, str) or len(output) > MAX_OUTPUT_CHARS:
            raise ValueError("Invalid or oversized diagnostic output")
        checked = score(output, row)
        if checked["correct"]:
            counts["correct"] += 1
            continue
        kind = "wrong_answer" if checked["candidate"] else "invalid_plan"
        counts[kind] += 1
        if not score(row["chosen"], row)["correct"]:
            raise ValueError("Correction failed arithmetic verification")
        groups[(row["family"], row["language"])].append(row)
    # Round-robin across family/language groups; deterministic and bounded.
    selected = []
    for i in range(MAX_PER_GROUP):
        for key in sorted(groups):
            if len(selected) >= MAX_REPLAY:
                break
            if i < len(groups[key]):
                selected.append(groups[key][i])
    report = {
        "corpus_sha256": manifest["corpus_sha256"],
        "diagnostic_counts": dict(counts),
        "diagnostic_examples": len(rows),
        "replay_examples": len(selected),
        "replay_ids": [r["id"] for r in selected],
        "replay_by_group": dict(Counter(
            r["family"] + "/" + r["language"] for r in selected)),
        "training_examples": len(rows) + len(selected),
        "heldout_used_for_replay": False,
        "model_generated_targets": False,
        "independent_semantic_review": False,
        "automatic_promotion": False,
    }
    return rows + selected, report
