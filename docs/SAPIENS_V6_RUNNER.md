# V6 stage 09 — explicit CPU runner preparation
No automatic workflow or execution added. Default CLI mode prints only the
plan. Preflight and training require distinct confirmations, the exact
experiment commitment and both pinned archives. No download by default.
Preflight verifies the V5 audit, V3 lineage, actual tensors, token budget,
one forward pass and restoration. No optimizer is constructed in preflight.
Training runs two matched arms separately, with actual per-example objective,
clipping, immutable checkpoints, paired retention replay and reset optimizer
after rejected states. Each arm starts from the original adapter; selected
artifacts are separate, no promotion. Partial evidence is not a valid trial.
Time guard checks each update and each generation; POSIX watchdog is an
additional bound. Native operations may delay signals: a future explicitly
authorized execution must use an independent process/job wall-clock timeout,
no automatic retry, and preserve immutable source artifacts. If setup is too
slow or any trial fails, abort rather than claim a complete comparison.
The actual tokenizer, archives, CPU latency and torch path are NOT exercised
by the software-only CI tests. No runtime or quality guarantee. Real preflight
and explicit training authorization remain mandatory; no final heldout access.
