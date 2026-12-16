# R1 secured engine preparation
The R1 diagnostic (run 49748164088, artifact 16975004915) is successful.
Bind training preparation to its exact ZIP, canonical report and plan SHA-256.
The entire ZIP and original V3 ZIP are verified before model loading; raw
observations are replayed and all 120 tensors compared to V3. Training
uses the R1 batch schedule and evidence replay, not the legacy schedule.
Each arm verifies the real baseline before constructing the optimizer.
Frozen tensor checks, exact rollback, optimizer reset, finite gradients,
24 updates/arm, 8-update checkpoints, parent watchdog and no promotion
remain in force. Environment/tokenizer/base/source checks remain strict.
The two arm order is fixed, and a timing screen is not a runtime guarantee.
The approved report path for reinforced training is the ZIP, not JSON.
TRAINING_ENABLED=False intentionally blocks even TRAIN-V6-R1-ONCE.
No training workflow is added or activated. A separate authorization,
activation review, exact commit and external 30-minute job timeout are
required later. CI uses synthetic observations; no real optimizer run.
A code gate is not a security boundary against an arbitrary code editor.
