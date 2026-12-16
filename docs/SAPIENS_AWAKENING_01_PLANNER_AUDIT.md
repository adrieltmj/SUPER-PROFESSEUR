# SAPIENS AWAKENING 01 — Planner audit
Parent c8aca22b0cf9ed2e075b0d14a80ae20ce7342607.
Original planner and legacy planner tests matched their repository Git blob IDs.
Baseline isolated suite: 532 passed in 4.68s.
Fifteen new regression tests: 11 failed, 4 passed before correction.
Changes: numeric output field allowlist checked against producer tool,
16000-byte UTF-8 proposal limit in addition to character limit, rejection
of lone surrogate and nonfinite JSON values, validation of ModelResponse
and provider identifier. Conditional numeric outputs may still be absent
at runtime (e.g. a linear equation with infinitely many solutions);
the executor rejects unavailable references. Science nested outputs and
retrieval text cannot serve as numeric scalar references. Valid forward
dependencies remain supported. No automatic execution or semantic certification.
Final isolated combined suite: 557 passed in 4.58s, including 10 existing
planner tests and 15 new tests. Synthetic providers only. Full legacy
suite, full application startup and genuine model semantic evaluation
remain outstanding. No actual model inference, training, compilation,
new GitHub Actions or RunPod activation.
