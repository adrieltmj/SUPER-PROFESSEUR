"""Operator-controlled qualified CPU checkpoint integration.

A trusted operator pins the manifest digest outside this file. Reviewer
attestations are not cryptographic proof of independent authorship.
"""
import argparse
import json
import re
from pathlib import Path
from .sapiens_independent import digest, grade, validate_hash, read
from .sapiens_cpu import MODELS

REVIEW_FIELDS = ("external_authorship_reviewed", "contamination_reviewed",
                 "inference_logs_reviewed", "pedagogy_reviewed",
                 "compatibility_reviewed", "rollback_rehearsed")

def identity(value):
    if not isinstance(value, str) or value.count("@") != 1:
        raise ValueError("Invalid model identity")
    model, revision = value.split("@")
    if model not in MODELS or not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Unsupported immutable CPU checkpoint")
    return model, revision

def prepare(prompts, key, key_sha256, baseline, candidate, review):
    old = baseline.get("model_identity")
    new = candidate.get("model_identity")
    identity(old)
    identity(new)
    if old == new:
        raise ValueError("Candidate must differ from baseline")
    b = grade(prompts, key, baseline, old, key_sha256)
    c = grade(prompts, key, candidate, new, key_sha256)
    if not c["objective_thresholds_met"]:
        raise ValueError("Candidate failed objective thresholds")
    if not all(b["checks"][k] for k in ("domain_coverage", "all_calls_complete", "critical_cases_present")):
        raise ValueError("Baseline is incomplete")
    if any(not y["correct"] for x, y in zip(b["records"], c["records"]) if x["correct"]):
        raise ValueError("Previously correct case regressed")
    if sum(d["correct"] for d in c["domains"].values()) <= sum(d["correct"] for d in b["domains"].values()):
        raise ValueError("No measured gain")
    binding = {"candidate_report_sha256": digest(candidate),
               "baseline_report_sha256": digest(baseline),
               "prompts_sha256": digest(prompts), "key_sha256": key_sha256}
    if not isinstance(review, dict) or set(review) != set(binding) | set(REVIEW_FIELDS) | {"reviewer"}:
        raise ValueError("Missing operator review")
    reviewer = review["reviewer"]
    if not isinstance(reviewer, str) or not reviewer.strip() or len(reviewer) > 160:
        raise ValueError("Reviewer required")
    if any(review[k] != v for k, v in binding.items()) or any(review[k] is not True for k in REVIEW_FIELDS):
        raise ValueError("Review incomplete or not bound to evidence")
    return {"schema": 1, "candidate": new, "rollback": old,
            "evidence": binding, "review_sha256": digest(review),
            "objective_thresholds_met": True, "no_case_regression": True,
            "reviewer_attestation_received": True,
            "independence_cryptographically_verified": False,
            "automatic_promotion": False}

def verify_manifest(manifest, pinned_sha256):
    validate_hash(pinned_sha256)
    if not isinstance(manifest, dict) or digest(manifest) != pinned_sha256:
        raise ValueError("Qualification manifest digest mismatch")
    if set(manifest) != {"schema", "candidate", "rollback", "evidence", "review_sha256",
                         "objective_thresholds_met", "no_case_regression",
                         "reviewer_attestation_received", "independence_cryptographically_verified",
                         "automatic_promotion"}:
        raise ValueError("Invalid qualification manifest")
    if type(manifest["schema"]) is not int or manifest["schema"] != 1:
        raise ValueError("Unsupported manifest version")
    for k in ("objective_thresholds_met", "no_case_regression", "reviewer_attestation_received"):
        if manifest[k] is not True:
            raise ValueError("Qualification gate not passed")
    for k in ("automatic_promotion", "independence_cryptographically_verified"):
        if manifest[k] is not False:
            raise ValueError("Unexpected manifest claim")
    evidence = manifest["evidence"]
    if not isinstance(evidence, dict) or set(evidence) != {"candidate_report_sha256", "baseline_report_sha256", "prompts_sha256", "key_sha256"}:
        raise ValueError("Missing evidence commitments")
    for h in [manifest["review_sha256"], *evidence.values()]:
        validate_hash(h)
    candidate = identity(manifest["candidate"])
    rollback = identity(manifest["rollback"])
    if candidate == rollback:
        raise ValueError("Invalid rollback")
    return candidate

def configured_qualified_provider(path, pinned_sha256, *, warm_cache=False):
    """Explicit local-only activation; no fallback to an unqualified model."""
    from .sapiens_v7_cpu_worker import SupervisedCPUModel
    from .providers import ModelRouter
    model, revision = verify_manifest(read(Path(path)), pinned_sha256)
    from .sapiens_resources import require_cpu_preflight
    require_cpu_preflight(model)
    if type(warm_cache) is not bool:
        raise ValueError('Invalid warm cache option')
    if warm_cache:
        from .sapiens_v7_warm_cpu import WarmCPU
        return ModelRouter([SupervisedCPUModel(model, revision, runner=WarmCPU())])
    return ModelRouter([SupervisedCPUModel(model, revision)])

def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("prompts", "key", "baseline", "candidate", "review", "output"):
        p.add_argument("--"+name, type=Path, required=True)
    p.add_argument("--key-sha256", required=True)
    a = p.parse_args()
    manifest = prepare(read(a.prompts), read(a.key), a.key_sha256,
                       read(a.baseline), read(a.candidate), read(a.review))
    with a.output.open("x", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print(json.dumps({"manifest_sha256": digest(manifest), "activated": False}))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
