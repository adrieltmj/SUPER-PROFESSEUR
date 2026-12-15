# SAPIENS V0.26 — controlled qualified integration

This adds an optional CPU checkpoint activation path. It does not promote
any existing model. The operator must obtain fresh blind evaluation evidence,
grade both baseline and candidate on the same committed suite, and obtain
a separate reviewer attestation bound to both reports. A candidate must
pass the V0.25 thresholds, preserve every previously correct case, and
improve the aggregate score. All baseline calls must complete.

Use python -m super_professeur.sapiens_qualification --help to prepare
a manifest. The reviewer must attest to external authorship, contamination
review, authentic inference logs, pedagogy, compatibility and a rehearsed
rollback. These are human attestations, not independently authenticated
by this software. Keep the manifest and trusted digest in operator-controlled
storage. Never publish private test keys or review data in the repository.

To opt in, set SP_QUALIFIED_MANIFEST and SP_QUALIFIED_MANIFEST_SHA256,
unset SP_LOCAL_MODEL and SP_LOCAL_MODEL_FALLBACK, install the optional
CPU inference dependencies and pre-cache the exact allowlisted checkpoint.
Startup verifies the trusted manifest digest and loads only the pinned
checkpoint, with downloads disabled. Failure prevents startup; no silent
fallback. Normal unqualified experimental mode remains unchanged.

Rollback is an operator procedure: restore the previous trusted manifest
and its digest (or disable the qualified mode); restart and verify readiness.
The rollback identity is recorded, but is not automatically loaded or
certified. Back up the previous configuration and manifest before activation.
No live deployment or automatic switch. LoRA adapters, custom LOGOS
checkpoints, APK packaging, GPU routing and platform-level resource
qualification are not supported by this new path. No real candidate has
been qualified by this change alone.
