# SAPIENS AWAKENING 01 — Reasoning orchestrator audit
Parent 2c8890520e6281c7e18723c47f88a142ebd37387. Existing sapiens.py, sapiens_verify.py and intelligence.py
were reconstructed and matched pinned Git blob hashes before edits.
Baseline isolated local suite: 512 passed in 5.12s.
Twenty new regression tests: 16 failed and 4 passed before correction.
Validate direct plan and step types before graph traversal; cap recursive
input resolution to 1024 nodes per step; handle unavailable retrieval
backend; reject malformed tool results; fail closed on nonverified
computational results and block dependent steps. Retrieval remains
explicitly not independently checked and is exempt from that requirement.
Strict boolean and integer logic result types prevent equality coercion.
Final isolated combined suite: 532 passed in 4.36s.
The three changed or new Python files were checked against local Git
blob hashes. This is not a full checkout or the complete legacy SAPIENS
test suite. The node bound is not a byte or runtime quota. Verification
covers computational identities, not all output metadata, scientific
claims, or general reasoning ability. Full API startup, full legacy test
suite and live neural qualification remain pending. No model invocation,
training, compilation, new GitHub Actions or RunPod activation.
