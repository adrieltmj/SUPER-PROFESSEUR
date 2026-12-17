# LOGOS AUTONOMOUS CODING AGENTS V1

Deterministic immutable state machine coordinating six roles, limiting failed test retries to three and events to 24, and invalidating test evidence whenever code changes. REVIEWED means a workflow transition, not a deployment or a real-world quality qualification.

Trust boundary: a caller must authenticate the test verifier and bind its evidence to the actual tested candidate before setting trusted_test=True. Hashes alone do not authenticate evidence. This module is not a security boundary, executor, model runtime or sandbox. No agents were actually invoked by these tests. Neural integration, real execution and authenticated evidence are pending.

Reproduce: PYTHONPATH=tools python -m pytest -q tests/test_logos_code_agents.py

Local CPU evidence: 13 passed, no warnings after renaming a helper that pytest originally collected as a test. Tested module blob f810d477ebd11f09d9a693943c035281897d7490; tests blob 3821468a336c2306d9617bf6cdd5d68a599ae57a. No GPU training.
