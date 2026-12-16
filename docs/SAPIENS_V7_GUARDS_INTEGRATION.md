# SAPIENS V7 — guarded offline postprocessing

This opt-in module joins the numerical bridge, bounded logic verification, evidence sufficiency checks, and scientific protocol auditing. Use super_professeur.sapiens_v7_guard_integration.evaluate_reviewed with independently reviewed evidence. The native sapiens_indexed.inspect is bound at the integration boundary. Science protocol and audit are explicit separate calls.

## Local native validation, 2026-12-16

Base commit: 00452ae74e8e67e36d8ce45bc3faa9714a588e9e. A local subset of the repository was reconstructed and all 19 Python module Git blob hashes checked against the pinned commit. Python 3.13.5; pytest: 133 passed, 17 subtests passed. Of these, 18 cases exercise the real native inspector, including 13 new cases; 115 are prior local component and receipt tests. This is not a complete repository checkout or full-repository CI. The original 107 prototype tests remain local and are not all present on this branch. The new native test file is added here, alongside the existing native and receipt test files.

To reproduce the committed focused tests in a checkout:

    python -m pytest -q tests/test_v7_guard_native.py tests/test_v7_guard_native_cases.py tests/test_v7_guard_receipts.py

Coverage includes the six arithmetic problem families, reviewed data mapping, distractors, fractions, decimals, negative values, insufficient evidence, unapproved constants and zero divisors. The fixtures supply the expression and reviewed mapping; they do not establish independent neural reasoning.

No training, neural inference, workflow changes, release enablement or automatic invocation. A tool-assisted candidate is never a verified semantic claim or a neural score improvement. Main remains unchanged pending further validation. No new GitHub Actions or RunPod execution was requested by this change.
