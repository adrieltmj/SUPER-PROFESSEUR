# TITAN 91–95 — industrial preparation

91: actual streamed body byte accounting before parsing, duplicate and inconsistent Content-Length rejection; existing authentication retained. No external penetration test, slow-client timeout or total process memory limit. Keep local-only deployment.

92: trusted operator SQLite online snapshot, integrity and foreign-key checks, SHA-256, exclusive destination, restoration to new path with sessions revoked. Backups contain sensitive plaintext data, including password hashes. Store in a private encrypted volume; do not upload. Destination publication is non-overwriting but not crash-atomic. No live database switch or automatic cloud backup. CLI: python -m super_professeur.titan_backup backup DATABASE SNAPSHOT; restore SNAPSHOT NEW_DATABASE SHA256. Stop service before deliberately switching SP_DATABASE after checking restore.

93: targeted Linux, Windows and macOS Python CI matrix for runtime, backup and body guard. Android native/Termux execution and graphical application compatibility not qualified.
94: bounded in-process concurrent health/readiness benchmark with throughput, p50/p95, temporary database, no network traffic. Not a production load test.
95: desktop CI and operational checklist below; release blocked pending independent review, Android qualification, model quality, UI, actual release artifacts and rollback exercise.

## Release readiness checklist
- Confirm all CI jobs at the exact release revision.
- Run external security review and production network/load tests.
- Verify private backups on each supported platform and exercise rollback.
- Test Android, desktop UI, accessibility and offline behavior on actual devices.
- Validate trained model and pedagogy independently; do not claim certification based on unit tests.
- Produce signed installable artifacts and document checksums and update/rollback process in final release phase.

No GPU rental, full build, main merge or release performed.
