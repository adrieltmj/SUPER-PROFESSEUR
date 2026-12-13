# V0.25 diagnostic — 2026-12-13

Run 49084119854, commit 741bf0250f8bfc49768d470eee703af584137c0d.
Artifact 16664081612, ZIP SHA256 366dafd9071948fc0b801143a52e829bf5a5d0e92c5ddf5f59beb03ee8805ca4 verified against downloaded bytes.
Contains rejected_adapter.safetensors and report.json.

Validation 29 -> 26/48; transfer 12 -> 24/48; structural diagnostic 0 -> 0/48.
128 optimization steps; 352 contrastive examples; all 12 replay strata represented; base digest unchanged.
All eight product cases predicted N1+N2. All eight discount cases failed.
All 24 (N1-N2)*N3 cases predicted N1*N2-N3; all 24 (N1+N2)/N3 cases predicted N1/N2*N3.
Previous preference loss had negatives only for foundation examples, not compositional examples. This is a plausible contributor, not a proven cause.

V0.26 adds training-only operation-order contrasts and distinct mirrored composition families. Keeps the 512 example cap, original held-out rows, all historical gates and frozen base. No claim of gain until measured. Repeatedly observed held-out structures are development diagnostics, not independent external validation.
