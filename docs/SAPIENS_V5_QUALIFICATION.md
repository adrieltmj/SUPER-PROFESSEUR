# V5 stage 10 — qualification, not promotion
Replay recorded adaptive batches, training-only feedback, development
grading, rate changes, ranking pair counts, and checkpoint selection.
Check the source archive, frozen base and actual selected adapter.
The pinned V4 run selected step 0; verify its actual tensors against
the V3 baseline before treating them as the same state. Evaluate
84 reserved V5 cases on V3 and, only if distinct, V5; evaluate the
348 historical cases on the distinct candidate. Compare against the
pinned V3 historical observations. Require a distinct adapter, strict
gain, no paired losses, at least 80% per stratum/language and complete
groups, zero critical failures, historical fresh and transfer gains,
historical retention at least 95%, and no historical regression.
A baseline-retained result fails qualification and skips duplicate
candidate evaluation. Evaluation requires EVAL-V5; no automatic
workflow or model promotion. Replay verifies internal evidence
consistency, not authenticity of observations or intermediate tensor
restores. Final suites remain synthetic, not independently authored.
Actual model diagnostics, training and qualification remain unexecuted.
