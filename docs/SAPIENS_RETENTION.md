# Corrective retention gate
The V2 matched continuation now adds the same 48 original training anchors
to both experimental arms (12 family/language buckets, 4 examples each).
Maximum continuation exposure per arm: 144 examples, 36 steps. The
initial 384-example phase is unchanged. The 72 fresh retention tasks span
six legacy arithmetic families and two languages; no evaluation answers
are added to training. Each family must score at least 9/12 and each
language at least 27/36. Every previously correct case must remain correct;
equal aggregate scores cannot conceal regressions. Compare both continuations
against the common post-V2 snapshot, and require targeted aggregate retention
not below the control. Raw outputs are retained for auditing.
This does not establish retention of all pretraining knowledge, or even
retention from the original V1 checkpoint to V2. Broader external benchmarks,
checkpoint-specific tests and genuine learner evaluations remain necessary.
The anchors and thresholds are engineering choices; no real run launched.
