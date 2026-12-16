# V6 stage 08 — matched experimental integration
No execution or authorization. Use the pinned 135M base and retained
adapter, two arms (supervised and contrastive), same seed, corpus and
frozen ordering generated from the curriculum using synthetic perfect
answers. This is a controlled ordering, not observed mastery or live
adaptation. Each arm has at most 24 optimizer updates, four examples
per update, two rehearsal and two corrective, 8-update checkpoints.
48 total updates; proposed 30-minute combined limit including 2-minute
reserve, at most 14 minutes per arm. The future runner must enforce
hard wall-clock limits, including setup and evaluation, and restore on
abort. Repeated checks may dominate cost. Do not start if preflight
cannot fit the approved budget. Tokenizer preflight rejects truncation.
The objective audit checks reported per-example losses, selected negative
pairs, gradient clipping and rate; actual gradients and tensor digests
must be measured by the future runner. Replay stage 06 retention gate
on 76 checks per checkpoint, with restoration and frozen-base checks.
Matched runs must share initial observations, tokenizer and environment.
Unequal exposure is explicitly marked; no causal superiority, independent
quality claim or automatic promotion. Larger-model comparisons remain
separate and unexecuted. Synthetic tests do not constitute training.
