# OMEGA FINAL — V7 HTTP integration

Adds five authenticated, rate-limited routes under /v1/sapiens/v7: status, athena/guided, calculation/check, prometheus/protocol, prometheus/audit. The application factory mounts the router. No provider, model inference, training or qualification endpoint is introduced. Calculation evidence is client-declared and never independently certified. Scientific protocols and commitments do not establish external authenticity or discoveries. ATHENA history is client-declared.

Focused local suite: 231 tests and 101 subtests passed, including 12 new HTTP tests using a standalone FastAPI app with test authentication and rate limiter. The full application factory and actual database-backed authentication, full repository CI, UI, cross-platform deployment and neural inference are not yet validated. Existing 0/56 neural score remains unchanged. Main branch is not merged. No training, inference, CI dispatch, compilation or RunPod activation was requested.

Reproduce: python -m pytest -q tests/test_v7_*.py
