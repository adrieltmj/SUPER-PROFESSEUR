# V4 stage 10 — experimental qualification (draft)
The offline checker regenerates the canonical 832-example schedule and
the 42/84 development/final split; checks source V3 lineage, actual
optimization exposure, finite losses and expected contrastive pair
counts, and replays every raw development observation to verify the
selected checkpoint and stopping decision. Evaluation restores the
source adapter and selected adapter and checks tensor digests.
Explicit EVAL-V4 is required for inference. No optimizer is used.
The paired final evaluation uses 84 new cases for each state and 348
historical cases for the candidate (516 generations total), with
existing V3 observations reused. Qualification requires no previously
correct final or historical case lost, strict final gain, >=80% in
each domain/language and complete groups, no critical failures,
historical fresh and transfer gains, and >=95% historical retention.
A baseline rollback cannot qualify as a new model. The old V3 suites
are diagnostic, not untouched test data. New suites are synthetic
and publicly reproducible, not independently authored or authenticated.
No product release, independent scientific certification or automatic
promotion. Stage 10 code and unit tests are pending predecessor CI.
No workflow, training or paid GPU is triggered by this draft commit.
