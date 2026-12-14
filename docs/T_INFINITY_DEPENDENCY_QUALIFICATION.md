# RC2 — dependency qualification

Run in a dedicated virtual environment from the exact candidate commit. Save the JSON report and separately record the commit, target OS, architecture, interpreter and test evidence.

```sh
python -m super_professeur.professor_infinity_dependencies
python -m pytest -q tests/test_professor_infinity_dependencies.py
```

The report inventories installed distributions (including tooling), detects duplicate normalized names, computes a canonical inventory SHA-256 and runs pip check. It deliberately does not inspect private package URLs, environment variables or credentials. The inventory digest identifies metadata, not wheel bytes.

For a public advisory scan, separately install a reviewed version of pip-audit in the dedicated environment, then explicitly permit the scan:

```sh
python -m super_professeur.professor_infinity_dependencies --audit
```

This sends package names and versions to public advisory services and must not be used for confidential package inventories without approval. No package upgrades or automatic fixes. Missing, skipped, malformed or mismatched results cannot count as clean. A private/local distribution may be unscannable; review it independently. No-known-findings means only known advisories at scan time.

Before distribution, resolve and review full target-specific transitive dependency locks with trusted wheel/source SHA-256 hashes, including build tools. Install using pip --require-hashes in an isolated environment, verify licenses, platform wheels and native libraries, scan the resulting environment, and repeat tests. Python metadata alone cannot prove artifact integrity, absence of malware, or reproducible builds. Docker's floating base-image tag also remains a reproducibility gap. No vulnerability scan, final hash lock, installer build or publication is asserted by this change.

Reference: https://github.com/pypa/pip-audit
