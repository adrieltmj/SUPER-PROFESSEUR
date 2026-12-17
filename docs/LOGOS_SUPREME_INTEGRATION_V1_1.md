# LOGOS SUPREME INTEGRATION V1.1

Single-process operator-controlled coding workflow: agent transitions, context selection, bounded model proposals, static repair checks and authenticated external test jobs. Rejects static failures, pins verifier key and suite/image, binds evidence to the pending candidate, requires retesting after optimization, counts rejected model calls toward 24 attempts. Requires an explicit trusted operator verdict on the pending candidate after model review. Refuses nested model calls and releases the guard on backend failure. Never marks a candidate ready for release.

Limitations: trusted caller and backend; no actual model inference, sandbox execution, thread safety, persistent session or durable replay store, timeout enforcement, or deployment. The operator verdict is an API argument from a trusted caller, not a separately authenticated human identity. Memory, learning, metacognition and scientific discovery remain separate modules. All test evidence and model responses are simulated.

Local CPU validation: initial 164 passed in 0.34s; corrected suite 168 passed in 0.29s (153 previous, 15 controller tests). Tested source blob 8fe7e0d31499e4238bc9d088f33dce573bd235ce; tests blob ee721826cc19b69c20d27fde07b9b2178b6caabc. Reproduce controller tests: PYTHONPATH=tools python -m pytest -q tests/test_logos_supreme_integration.py. No GPU or training.
