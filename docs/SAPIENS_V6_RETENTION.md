# V6 stage 06 — paired retention
Protect all correct responses on the canonical 56 V5 development cases
and 20 reformatted method probes derived from ten development groups.
These are 76 response checks but only 56 underlying questions, not
independent new test data. Never score the reserved final holdout.
At each eight-update checkpoint, a new adapter is selected only if it
retains every previously correct baseline and best-state response and
gains at least one additional correct response. Any unselected changed
adapter requires actual restoration and optimizer reset acknowledgment.
Three consecutive non-improving checkpoints stop the experiment;
explicit budget/curriculum stops also require final selected-state
and frozen-base digest verification. Identical adapter observations
must be deterministic. This module validates reported evidence; it
does not itself restore tensors, launch training or prove retention.
The trainer must independently compute tensor digests and enforce
the restore/reset contract. Repeated generation of 76 checks can
dominate CPU cost; stage 08 must budget the evaluation overhead.
Thresholds and cadence are conservative experimental choices.
