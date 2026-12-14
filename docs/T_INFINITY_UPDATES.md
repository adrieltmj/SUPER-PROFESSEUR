# T. INFINITY 199 — local update registry

This prototype stores at most eight opaque software bundles of at most 8 MiB each in a dedicated operator-controlled SQLite database. Never use the database for model weights, learner records or credentials. Do not use it as a substitute for a full application installer.

1. Obtain the expected SHA-256 from an independently trusted release channel.
2. Stage the bytes with the expected checksum. Versions are immutable.
3. Bootstrap a known-good release after an external health check.
4. Explicitly approve a candidate; the registry retains the last stable pointer.
5. The future installer must verify and load the candidate, run independent health checks, and confirm only on success.
6. If startup was interrupted or validation failed, call recover_pending() before loading another version. This restores the stable registry pointer, not files installed by a separate installer.
7. A previously retained release can be selected explicitly using the same approval and validation cycle.

SQLite transactions protect the registry state from incomplete commits; this is not a backup against disk loss or a hostile local administrator. Checksums alone do not authenticate publishers. The operator must protect the database and trusted digest channel. No download, extraction, executable loading, actual installer rollback, automatic startup hook, signature verification, migrations or model/data changes are implemented. Native release and failure-injection tests remain required before publication.

Tests: python -m pytest -q tests/test_professor_infinity_updates.py
