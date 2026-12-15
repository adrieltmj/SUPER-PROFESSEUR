# Phase 7 — Controlled continual learning preparation

Original synthetic arithmetic curriculum only. No private documents, student interactions, VERITAS claims, external benchmark answers or arbitrary model outputs are used as training targets.

A local diagnostic JSON array contains exactly one {id, output} per original training task. The module regenerates and validates the canonical corpus, independently regrades each response through the existing bounded arithmetic checker, and produces a replay dataset containing all 192 original training examples plus one additional copy of each failed example (maximum 384). Canonical targets only. Exact ID-set checks exclude validation/transfer examples. This prevents direct split mixing, not all possible semantic or pretraining contamination.

    python -m super_professeur.sapiens_continual replay train_diagnostic.json --output new_artifact_dir
    python -m super_professeur.sapiens_continual retention before.json after.json

Retention inputs contain validation and transfer arrays with exact IDs and bounded raw outputs, not self-reported pass flags. Both sets are regraded; provisional gate requires gains on both splits, >=36/48 each and zero previously correct cases lost. Family-level scores and checksums are recorded. Reports do not authenticate the origin of outputs, verify model execution or certify independent generalization. An external untouched evaluation and review remain mandatory. Replay weighting is not proof against catastrophic forgetting.

Output files refuse overwrites, but are not an atomic artifact bundle or immutable signed registry. No adapter training, model download, GPU rental, model promotion or RunPod deployment is triggered. This preparation module does not change the pinned existing CPU pilot, and the pilot does not yet consume replay files. A later operator-controlled training runner must validate the replay manifest, pin model revisions, evaluate actual outputs, retain baseline and candidate artifacts separately, and enforce rollback before any release.
