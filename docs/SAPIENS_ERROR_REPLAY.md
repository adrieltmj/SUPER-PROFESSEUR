# SAPIENS — V0.23 training-only error replay

The optional `--error-replay` flag on the CPU LoRA pilot first evaluates the
192 original training examples with the frozen baseline. It recomputes
correctness from the canonical arithmetic targets, ignores provider failures
as learning examples, and retains all 192 originals. Up to 48 distinct wrong
or invalid training examples are repeated once, round-robin across
family/language buckets, using only original verified completions.
No generated answer text becomes a training target. Validation and structural
transfer are not used to select replay examples. Unknown IDs, duplicate
records and incomplete reports are rejected. The manifest records categories,
selected IDs and replay digest. The original mode remains unchanged.

Maximum training size: 240 examples, 60 optimizer steps, one epoch; the
optional mode adds 192 baseline calls. It is an experimental design, not proof
of learning improvement. A comparison against the original training pilot
with equivalent compute and a new independent holdout is still required.
The existing synthetic before/after gate is unchanged. No automatic promotion,
no GPU, no new paid job or release is initiated by this change.
