# ATHENA ADVANCED TECHNOLOGIES V8 — Candidate corpus

This additive pilot creates 108 new original French question/explanation pairs for
the 36 existing technology objectives (6 disciplines × 6 curriculum stages).
Each objective has two distinct training scenarios and one development-validation
scenario. Counts indicate syllabus coverage, not proficiency or independent review.

## Split and provenance controls

- 72 candidate SFT rows and 36 development-validation rows; 108 declared
  scenario families, no numeric variants assigned to another split.
- Every row carries its curriculum target, pinned curriculum source revision,
  origin (original synthetic), French language, content-derived identifier, and
  normalized prompt SHA-256 fingerprint. Numeric formatting, case and punctuation
  are normalized before exact duplicate checking.
- A candidate must not reuse fingerprints from the prior local ADRIEL question
  bank, science splits, enriched/advanced/professional examples, technology
  teaching/transfer and 180 review prompts. This is bounded to those known banks;
  it is not a semantic similarity, authorship, external-source or factual
  certification. Concepts may intentionally overlap the existing curriculum.
- Export produces exactly one split per new directory with a SHA-256 manifest;
  no file is overwritten. The 72 training rows use the previous ADRIEL chat
  message shape. Validation is development-only; its answers are visible in
  this repository and must not be used for optimization updates.
- The final examination is deliberately absent. A separate reviewer must
  author and protect distinct families and answers; a metadata-only check can
  reject known normalized prompt/family collisions before independent evaluation.
  Passing this metadata check does not verify semantic disjointness or reviewer
  independence. No training or final qualification is authorized by this module.

## Reproduce without GPU

From the checkout root:

```sh
python -m tools.athena_technology_corpus --split train --output /tmp/athena-v8-train
python -m tools.athena_technology_corpus --split validation --output /tmp/athena-v8-validation
python -m pytest -q tests/test_athena_technology_v8.py
```

If either output directory already exists, use a new directory. Keep validation
separate from training. The existing V3 trainer pins a different dataset hash;
it must not be repointed to this candidate without a separately reviewed
training configuration and approval. No weights, learner data, external
service calls, application build or GPU sessions are introduced here.

## Next gate

Independent technical review of all references and coverage, expand examples
with diverse authentic tasks, freeze a reviewed dataset, prepare a new sealed
evaluation, and qualify in a bounded comparison against the untouched base
model. The 108 cases are a pilot, not proof of university or professional mastery.
