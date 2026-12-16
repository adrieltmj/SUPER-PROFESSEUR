# V5 stage 03 — adaptive ordering
Integrates the 368 protected historical anchors from stage 02 with
368 future corrective rows. Four blocks of 46 batches, each with two
anchors plus one fresh English and one fresh French exercise.
The structural difficulty target progresses from 0 to 1 to 1 to 2.
Within the closest available difficulty tier, prioritize families with
higher smoothed error rates on completed corrective training rows.
Each row is used once; no reserved evaluation prompt may enter the
planner. Feedback must cover the preceding block in exact row order.
No optimizer or model calls are made by the planner; a future runner
must supply genuine observations in English/French order within each
batch, regardless of rotated training positions. The included fixtures
test ordering and mutation guards, not model performance. The final
corrective corpus and feedback measurement protocol are still pending.
Difficulty is a heuristic; adaptation and improved retention require
experimental verification. No training or RunPod activation.
