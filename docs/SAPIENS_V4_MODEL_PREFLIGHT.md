# V4 full-model preflight (draft)
Before any authorized training, restore the V3 final adapter onto the
immutable SmolLM2-135M-Instruct base and check both tensor digests against
the V3 lineage. Tokenize all 832 supervised examples and all available
contrastive negatives without truncation. Run one bounded forward pass
on the longest positive example, verify finite loss and unchanged
parameters. Record resources, token lengths, hashes and zero optimizer
steps. Use explicit PREFLIGHT-V4 confirmation, and allow downloads only
when the operator authorizes them. No training or workflow starts from
this commit. A full-model forward pass does not certify learning,
backward memory requirements or future quality.
CPU pilot minimum: 2 logical CPUs, 4 GiB available RAM, 4 GiB free disk.
Allow additional RAM/disk margin for Python and model artifacts; actual
training peak memory/time must be measured rather than guaranteed.
The current runner is CPU-only; do not treat GPU rental as necessary.
