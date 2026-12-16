# V4 stage 08 integration and stage 09 — frozen synthetic evaluation
The explicit runner consumes the deterministic 208-batch rehearsal plan
rather than shuffling it again. It restores the V3 final adapter and
checks lineage; uses completion-only supervision and contrastive ranking
for canonical indexed rows with negative examples. A lower experimental
learning rate (0.0003) is chosen to limit destructive changes.
It evaluates at step 0 and each 52 steps; saves actual safetensors for
the initial and selected checkpoints, writes raw observations, rejects
baseline regressions, stops after two non-improvements, restores the
selected snapshot and verifies its digest and frozen base. On an
exception after baseline capture it restores the baseline in memory.
The stage 09 sets use 42 development and 84 final cases across seven
strata and two languages, with different templates/numeric ranges,
three questions per group, and prompt exclusion against historical
training and evaluation. The final suite is not queried by training.
Commitments are written before optimization. These are synthetic
engineering tests, not independent human-authored benchmarks. Stage
10 must implement final paired qualification and replay of selection
evidence. Test real tensors only when optional dependencies exist.
No workflow dispatch, training or model download is performed by
this commit. Operator confirmation TRAIN-V4 is required to invoke CLI.
The design remains a draft pending predecessor CI.
