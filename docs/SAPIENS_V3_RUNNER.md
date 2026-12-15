# V3 staged execution
Preflight Foundation run 49600729397 passed. Five sequential manual CPU
jobs, each with a 30 minute timeout (up to 150 runner minutes total).
No automatic launch; exact RUN-V3 confirmation required. V2 source
artifact 16903087567 from run 49588827768 must still be available
(expiry recorded 2026-12-29). Baseline is evaluated before training.
Arithmetic continuation and mixed continuation save independent safetensors
and lineage reports before evaluation. Separate evaluator jobs restore
and verify digests; final gate regrades three states. Artifacts retained
14 days, including on failures if files exist. No optimizer mid-step
resume; recovery is at completed stage boundaries, with explicit CLI
commands or authorized rerun. A timeout may interrupt a stage before its
checkpoint exists. CPU dependency versions match successful V2 diagnostic.
Foundation CI does not prove actual neural runtime. No GPU activation,
training dispatch or final app build in this commit.
