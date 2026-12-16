# V7 corrective stage 06 — NEURAL RETENTION
Offline evidence gate with cumulative case-level protection, no optimizer or model.
The planned corrective suite includes 208 feedback rows from five preceding modules:
16 format, 32 grounding, 48 logic, 48 arithmetic and 64 uncertainty.
A candidate must preserve every previously correct case and gain a new correct
case to replace the retained adapter. A rejected changed adapter requires a
restoration acknowledgment, with frozen-base identity and optimizer reset.
Default patience is three non-improving observations. Raw evidence, SHA-256
identities and repeated observations are checked. The gate itself cannot verify
actual tensor bytes or optimizer state; a future authorized runner must perform
these operations using the existing snapshot-verification machinery. This module
does not replace historical retention protections.
14 isolated pytest cases passed locally using synthetic observations and a
standalone import; full package integration, actual 208-row suite assembly,
repository CI and actual neural retention remain unverified.
No workflow, inference, training, release or automatic promotion.
