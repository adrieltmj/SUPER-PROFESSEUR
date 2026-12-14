# Release candidate — local atelier

Candidate scope: portable offline Python launcher. Not a native installer, public service or production certification.

## Verified baseline

Commit eceac87f78f627ee756359f7de2cce8b9d7ab2e3, Actions run 49379910673: all five jobs successful, 1344 Python tests passed / 12 skipped / 1 warning per version, 26 Chromium tests passed, container check passed. These are baseline results, not results for this candidate revision.

The 12 Python skips include one browser module (covered separately), ten missing torch cases, and one explicitly authorized real V3 integration case. Neural coverage and real V3 qualification therefore remain open. The warning is StarletteDeprecationWarning from TestClient using httpx. Investigate a compatible test dependency transition in a separately validated revision rather than suppressing warnings.

## Candidate hardening

The portable launcher binds only 127.0.0.1 and additionally validates the exact Host and any supplied Origin and Sec-Fetch-Site headers. Use the literal URL printed by the launcher, not localhost or a different port. Cross-origin browser access is refused. This is defense in depth, not local-process authentication. The raw teaching API factory is not protected by this launcher-specific guard; do not expose it publicly.

## Dependencies and packaging

Runtime metadata declares FastAPI and Uvicorn; test extras declare pytest and httpx. These are version ranges, not a reproducible lock or vulnerability scan. No claim of clean vulnerabilities. Before distribution, capture resolved dependencies and hashes for each target, verify integrity and licenses, perform a current advisory scan, then build and test installers on the target systems. Keep neural training dependencies and model artifacts outside the minimal runtime package.

## Release sequence

1. Re-run all five CI jobs for the exact candidate commit; inspect skipped cases and warnings.
2. Verify portable launcher and browser on actual Windows, Linux, macOS and Android environments.
3. Complete independent security and dependency audit, measured resource and load tests, recovery tests, and signed-update integration.
4. Collect the full evidence checklist and verify artifacts independently.
5. Obtain explicit operator release approval; only then merge, tag or publish native installers.

No release or merge is created by this document. All other gaps in T_INFINITY_QUALIFICATION.md and T_INFINITY_FINAL_INTEGRATION.md remain in force.
