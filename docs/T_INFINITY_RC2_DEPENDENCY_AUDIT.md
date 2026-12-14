# RC2 — dependency audit procedure

Use a dedicated, clean virtual environment for each target. The new audit module records installed distribution names and versions with a deterministic SHA-256 fingerprint, and optionally compares recorded SHA-256 entries against installed files. It is offline and does not install packages.

```sh
python -m super_professeur.professor_infinity_dependency_audit
python -m super_professeur.professor_infinity_dependency_audit --verify
python -m pip check
python -m pytest -q tests/test_professor_infinity_dependency_audit.py
```

A nonzero integrity-check exit may mean incomplete coverage, not corruption. Unhashed RECORD entries (including RECORD itself), scripts outside the installation root, unsupported algorithms and bounded-size exclusions are reported separately. A mismatch, missing recorded file or unreadable recorded file fails the check. Local metadata is not an independent trust anchor. This tool does not authenticate publishers, detect all malicious files or perform a vulnerability scan.

## Release requirements still open

- Generate target-specific resolved dependency locks, including transitive and build dependencies and trusted artifact hashes.
- Run a current advisory scan against the exact resolved environments; investigate findings and record tool/database versions.
- Review dependency licenses and provenance. Build from trusted artifacts and verify installation using the corresponding hash lock.
- Separate minimal runtime, development/test, and neural training environments.
- Repeat the full test suite, including optional neural cases when explicitly authorized.
- Do not treat a matching local RECORD or a package inventory as a signed SBOM, vulnerability clearance, or reproducible build.

No dependency version ranges are changed in RC2. No packages are installed or upgraded by the new module; no native build or release is initiated.
