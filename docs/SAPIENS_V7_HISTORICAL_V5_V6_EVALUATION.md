# V7 historical reconstruction: V5 evaluation and V6 method probes
2026-12-16. Offline reconstruction from the pinned V5 evidence generator and
V6 method-probe builder, using local exact rational arithmetic and the original
quantity extraction rules. The reconstructed development (56) and final (84)
suite SHA-256 digests exactly match V5 archive 16969446339 preflight commitments.
The 20 reconstructed method probes match R1 archive 16975004915 methods.json
suite SHA-256 and ordered record IDs. All three comparisons succeeded.
The existing historical guard screened 960 corrective rows against these
160 historical rows: zero exact normalized whole-field matches and zero
numeric-template matches. This is not a semantic contamination guarantee.
Full original package builders/exclusion checks were not executed. V4 sources,
V5 training material, V6 active positives, direct training and replay anchors
remain to be screened. No new GitHub Actions, inference, training or RunPod.
Stage 03 remains open; training and evaluation stay locked.
