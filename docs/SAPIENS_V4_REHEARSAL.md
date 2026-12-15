# V4 stage 07: retention-aware rehearsal (draft)
648 new V4 rows plus 184 original training-only rehearsal rows:
48 V1, 48 additional V2, 48 grouped V3 arithmetic and 40 V3 direct.
Old examples are sampled by family and language, with balanced YES/NO
conceptual targets and whole V3 arithmetic context groups. No held-out
questions or observed evaluation failures are copied into training.
The deterministic plan has 208 four-example batches; 184 contain one
rehearsal example and 24 contain only new examples. All 832 rows appear
exactly once. Exact normalized held-out prompt exclusion is checked.
The scheduler is a plan only: the existing train() function shuffles
rows, so a future explicit V4 runner must consume this schedule.
Retention gains and protection against catastrophic forgetting are
unverified. Checkpoint comparison on separate development evidence
is needed before qualification. No training, no model downloads,
no activation of remote machines. Draft pending earlier CI gates.
