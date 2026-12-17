# SUPREME EXECUTION VALIDATION V1 — attestation gate, runtime blocked

CodingSession optionally pins a distinct auditor key and runtime digest at construction. In dual-attestation mode, a passing or failing test result requires a separately authenticated isolation report bound to the exact job and result, with 16 mandatory controls. Mutations invalidate the last attestation. Incorrect attestations leave the pending job available for a legitimate retry. Legacy mode remains for compatibility and is explicitly labeled, not suitable for strict runtime qualification. Memory and learning still retain the original test proof, not the complete isolation attestation; durable attestation storage remains pending.

Local preflight: Linux root account, Docker/Podman/bubblewrap unavailable, unshare mount-proc refused. No candidate code executed, no real isolation verified. Attestation checks use synthetic assertions; HMAC establishes integrity under trusted keys, not physical enforcement or genuine auditor independence. Real executor, measured control checks, independent signer and durable audit store remain pending. No GPU, paid session or application compilation.

CPU regression: 217 passed in 0.42s (205 previous and 12 new). Reproduce: PYTHONPATH=tools python -m pytest -q tests/test_logos_supreme_execution.py
Tested source blobs b5d0411a55aac15067869a74be724b23cbc0333c and 4da8ebb10cf342771848644a2997f630e13f89ac; test blob 96d00fb5972a9e7fb1612a97a301ad937f1811b1.
