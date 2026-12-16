# SAPIENS V7 — stage 1–2: forensic audit and isolated exploration
R2 completed 48 updates, 24 each, but all six eight-step blocks returned to
the baseline and reset AdamW. All 48 raw gradient norms exceeded 1. Every
retained snapshot has the same 120 tensor values as V3 (460800 elements).
At steps 8/16/24, 8/8/12 raw responses differed from baseline in each arm;
there was no scored gain or protected-case loss. The two arms had identical
raw outputs at corresponding checkpoints. Rejected weights were not saved,
so their magnitude and continuous learning trajectory cannot be reconstructed.
Gradient clipping is a measurement, not proof of an inappropriate threshold.
The next controlled hypothesis changes only plateau restoration, using two
supervised arms on the exact R1 schedule. Keep baseline immutable; keep
temporary candidate snapshots, allow cumulative updates across zero-gain,
zero-regression checkpoints, restore on any protected-case loss, and restore
the best strictly improved state at completion. No promotion or held-out
score claim. If no candidate gains, retain the original. The policy is
implemented and tested as a pure state machine, not yet wired to a runner.
Future stages: real checkpoint/optimizer journaling, matched budget runner,
separate token-level format/expression/answer diagnostics, independent
curriculum improvements with disjoint questions, independent qualification,
then separate authorization. Do not tune on final holdout. Model capacity is
an untested hypothesis; test a larger base only as a distinct controlled study.
No training workflow or activation added.
