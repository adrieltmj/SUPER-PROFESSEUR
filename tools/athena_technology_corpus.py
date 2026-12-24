"""ATHENA V8: deterministic candidate SFT/dev corpus; never trains a model."""
import argparse
from collections import Counter
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re
import unicodedata

from .athena_technology_corpus_data import EXAMPLES
from .athena_universal_mastery import curriculum
from . import athena_technology_teaching as teaching
from . import athena_technology_tutor as tutor
from . import athena_technology_review_questions as review
from . import athena_adriel
from . import athena_science_corpus
from . import adriel_enriched, adriel_advanced, adriel_professional

VERSION = "athena-technology-v8"
SOURCE_REF = "10d8ad599372bd409daa985d213aac0f02103d46"
SYSTEM = "Tu es ADRIEL, professeur IA. Explique en français la méthode et le résultat, avec les hypothèses et limites utiles."
SPLITS = ("train", "validation")
HEX = re.compile(r"[0-9a-f]{64}")
FAMILY = re.compile(r"[a-z][a-z0-9-]{2,80}")


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def digest(value):
    return sha256(canonical(value)).hexdigest()


def fingerprint(text):
    """Normalize typography and digit variants; not a semantic duplicate detector."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("empty prompt")
    value = unicodedata.normalize("NFKC", text).casefold()
    value = re.sub(r"\d+(?:[.,]\d+)?", " # ", value)
    value = re.sub(r"[^\w#]+", " ", value)
    return sha256(" ".join(value.split()).encode("utf-8")).hexdigest()


def targets():
    return {r["id"] for r in curriculum()["targets"] if r["family"] == "technology"}


@lru_cache(maxsize=1)
def previous_fingerprints():
    """Known local banks, including prior science development/reserved prompts."""
    prompts = [q["question"] for q, _, _ in athena_adriel.questions()]
    prompts += [r["prompt"] for split in athena_science_corpus.generate().values() for r in split]
    prompts += [r["messages"][1]["content"] for r, _, _ in adriel_enriched.variants()]
    prompts += [q for _, _, _, q, _ in adriel_advanced.records()]
    prompts += [q for _, _, _, q, _ in adriel_professional.lessons()]
    for t in sorted(targets()):
        prompts.append(teaching.exercise(t, 0)["question"])
        prompts.append(tutor.TRANSFER[t][0])
        prompts.extend(review.exercise(t, i, "0"*32)["question"] for i in range(review.COUNT))
    return frozenset(map(fingerprint, prompts))


def generate(examples=EXAMPLES):
    if not isinstance(examples, (tuple, list)):
        raise ValueError("invalid examples")
    rows = {s: [] for s in SPLITS}
    seen = set(previous_fingerprints())
    families = set()
    counts = Counter()
    expected = targets()
    for target, split, family, question, answer in examples:
        if target not in expected or split not in SPLITS or not isinstance(family, str) or not FAMILY.fullmatch(family):
            raise ValueError("invalid target, split or family")
        if (not isinstance(answer, str) or not 20 <= len(answer) <= 3000 or
                not isinstance(question, str) or not 15 <= len(question) <= 2000):
            raise ValueError("invalid example content")
        fp = fingerprint(question)
        if fp in seen or family in families:
            raise ValueError("duplicate prompt or family: " + family)
        seen.add(fp)
        families.add(family)
        counts[target, split] += 1
        record = {
            "target": target, "split": split, "family": family, "language": "fr",
            "prompt_fingerprint_sha256": fp,
            "origin": {"type": "original_synthetic", "version": VERSION,
                       "curriculum_path": "tools/athena_universal_mastery.py",
                       "curriculum_ref": SOURCE_REF, "curriculum_target": target,
                       "independent_reviewed": False},
            "messages": [{"role": "system", "content": SYSTEM},
                         {"role": "user", "content": question},
                         {"role": "assistant", "content": answer}],
        }
        rows[split].append({"id": digest(record), **record})
    if counts != Counter({(t, s): n for t in expected for s, n in (("train", 2), ("validation", 1))}):
        raise ValueError("coverage or split count mismatch")
    return rows


def payload(rows):
    return b"".join(canonical(row) + b"\n" for row in rows)


def manifest(rows):
    if rows != generate():
        raise ValueError("noncanonical corpus")
    return {
        "version": VERSION, "model_candidate": "Qwen/Qwen3-14B",
        "targets": len(targets()), "known_prior_fingerprints": len(previous_fingerprints()),
        "splits": {s: {"rows": len(v), "families": len({r["family"] for r in v}),
                       "sha256": sha256(payload(v)).hexdigest()} for s, v in rows.items()},
        "duplicate_policy": "exact normalized prompts (digits masked) and declared family IDs",
        "semantic_contamination_checked": False,
        "independent_reviewed": False, "final_holdout": "external_not_supplied",
        "training_authorized": False, "mastery_certified": False,
    }


def audit_holdout_commitments(commitments):
    """Compare externally supplied fingerprints only; never reads answers.

    Each target must be represented. No claim of semantic disjointness,
    independence, or external authenticity follows from passing this check.
    """
    if not isinstance(commitments, list) or not 36 <= len(commitments) <= 10000:
        raise ValueError("invalid holdout commitments")
    rows = generate()
    old = set(previous_fingerprints())
    families = set()
    coverage = set()
    for v in rows.values():
        for row in v:
            old.add(row["prompt_fingerprint_sha256"])
            families.add(row["family"])
    for row in commitments:
        if not isinstance(row, dict) or set(row) != {"target", "family", "prompt_fingerprint_sha256"}:
            raise ValueError("invalid commitment fields; do not send prompts or answers")
        target, fam, fp = row["target"], row["family"], row["prompt_fingerprint_sha256"]
        if (not isinstance(target, str) or target not in targets() or
                not isinstance(fam, str) or not FAMILY.fullmatch(fam) or
                not isinstance(fp, str) or not HEX.fullmatch(fp)):
            raise ValueError("invalid commitment")
        if fam in families or fp in old:
            raise ValueError("overlapping family or prompt fingerprint")
        families.add(fam)
        old.add(fp)
        coverage.add(target)
    if coverage != targets():
        raise ValueError("incomplete holdout coverage")
    return {"rows": len(commitments), "targets": len(coverage),
            "normalized_disjoint": True, "semantic_disjoint_certified": False,
            "independence_verified": False, "training_authorized": False}


def export(path, split):
    """Export exactly one development split; mutable objects never escape checks."""
    if split not in SPLITS:
        raise ValueError("only train or development validation may be exported")
    rows = generate()
    summary = manifest(rows)
    path = Path(path)
    path.mkdir(mode=0o700, parents=True, exist_ok=False)
    output = path / (split + ".jsonl")
    with output.open("xb") as f:
        f.write(payload(rows[split]))
    info = {k: v for k, v in summary.items() if k != "splits"}
    info.update(split=split, **summary["splits"][split])
    (path/"manifest.json").write_bytes(canonical(info) + b"\n")
    return info


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--split", required=True, choices=SPLITS)
    args = p.parse_args()
    print(json.dumps(export(args.output, args.split), ensure_ascii=False, indent=2))
