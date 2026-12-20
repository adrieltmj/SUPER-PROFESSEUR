# ATHENA ADVANCED TECHNOLOGIES V7 — Spaced review

Additive local technology revision for ADRIEL / SUPER PROFESSEUR. Reuses the existing V6.1 protected backend and keeps the original practice progress, science records and learning files unchanged. The protected database receives a separate review table only when the new backend is explicitly chosen. Old plaintext V6 records are not migrated implicitly.

## Revision bank and policy

- 36 technology targets, five distinct French prompts per target: 115 instantiated arithmetic prompts from 23 templates and 65 fixed conceptual situations across 13 targets. All 180 prompt texts differ within their target; exercise identifiers bind each prompt to its review sequence. Exact fractions, decimal strings, listed choices and required units are checked.
- Enroll a target after its initial practice and near-transfer exercise have finished, whether or not progression was allowed. Initial review is due one day after successful progression, or immediately when review is needed.
- With consecutive correct answers, the interval after a review increases to 3, 7, 14 and 30 days. An incorrect valid answer resets the streak and the next interval to one day. Early, malformed, stale or duplicate submissions are refused without consuming a variant. Five review attempts exhaust the bounded bank for that enrollment.
- Record the elapsed time since the prior learning/review event, correct results and correct answers observed after at least 24 hours. A fully successful starting sequence reaches its fifth review after 55 elapsed days (1+3+7+14+30). These are configurable educational heuristics selected for this project, not empirically optimized learner-specific intervals.
- Questions are illustrative and visible in the repository. Repeated sessions may reuse prompts; passing does not demonstrate independently verified reasoning, general competence or long-term retention. The software schedules due questions but does not send reminders or prove actual elapsed time independently.

## Protected persistence

The new TechnologyRetentionStore extends the V6.1 backend and requires the same optional cryptography dependency (50.0.0 used in local tests), private POSIX filesystem and persistent secret. Review records are AES-GCM encrypted with domain-separated keys, and their replayed results/timing are checked against an authenticated state digest. Origin target evidence is revalidated at each operation; later activity on other origin targets is allowed when the current origin checkpoint is supplied. The caller must retain the latest origin and review checkpoints separately from the database rollback domain, just as in V6.1. A matching old database/checkpoint pair is still accepted, and external checkpoint storage/recovery remains an application integration task. Profile, record ID, keyed scope tag, update time and sizes remain visible as metadata. No key management, real learner data, external clock, app integration, independent assessment or training is included.

Example (protected local secret and external checkpoint storage must already be available):

```python
from tools.athena_technology_retention import TechnologyRetentionStore
store = TechnologyRetentionStore("private-athena", secret_key)
# origin_state is a prior protected learning state; use its current trusted checkpoint.
review = store.enroll_review(
    "learner_01", origin_state["session_id"], "computing:1",
    origin_checkpoint=origin_state["checkpoint"])
# Preserve review["checkpoint"] in the independent trusted store.
# Later:
review = store.review_status(
    "learner_01", review["review_id"], checkpoint=review["checkpoint"],
    origin_checkpoint=origin_state["checkpoint"])
# Submit only when review["due"] is true, using the current question ID.
```

## Verification

- V7: 12 native unittest methods passed, including all 180 prompt variants, 115 explicit numeric reference checks, all 36 protected target enrollments with five persisted reviews each, the simulated 55-day schedule and wrong-answer reset, exact due boundaries, restart, stale/malformed inputs, source progression, replay drift, encrypted record tampering, known checkpoint rollback limitation, concurrent submission and old protected-session compatibility.
- V4–V6.1: all 38 previous native unittest methods passed again (50 total native methods). V1–V3: 259 older parameterized cases passed earlier in the same local session via the temporary standard-library adapter for pytest's parametrization and expected exceptions; pytest is not installed.
- The 55 days are advanced using an injected test clock; no human retention observation or independent scientific review occurred. Full repository CI and OS qualification remain pending. No paid diagnostics, RunPod, model training or application compilation.

```sh
PYTHONPATH=tools:. python -m unittest discover -s tests -p 'test_athena_technology_v[4567]*.py' -v
```

Next proposed step: V8 technology corpus construction, provenance and strict training/validation/holdout separation, without initiating training.
