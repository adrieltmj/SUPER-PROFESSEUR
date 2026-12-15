# SAPIENS final audit — 2026-12-15
Verified GitHub Actions evidence, not a claim of general intelligence.

- V0.23 Foundation tests: 49578268568, success.
- V0.24 Foundation tests: 49578932421, success.
- V0.25 Foundation tests: 49579421897, success.
- V0.26 Foundation tests: 49579794314, success; Python 3.11, 3.12, 3.13 and Docker smoke checks passed.
- V0.22 CPU LoRA pilot: 49077520265, failure of quality threshold, not execution failure. 192 training examples, 48 steps, 460800 trainable and 134515008 frozen parameters. Adapter digest changed, base digest unchanged. Validation 0/48 -> 29/48; transfer 0/48 -> 12/48. Required 36/48 in each split; no promotion. Artifact 16661470220.
- Qwen2.5-Math-1.5B fresh public direct diagnostic: 49076977754, 20/24 correct, three wrong, one unparsed, all completed. Direct threshold passed, combined indexed threshold not established. Artifact 16662106545. Public pretraining exposure unknown.
- These experiments are different checkpoints and tasks; do not pool scores or attribute them to LOGOS V3.

Next controlled experiment: compare targeted error replay against a compute-matched control on a new precommitted evaluation set; the old validation and transfer cases are now development evidence. Do not use their answers for training. No automatic promotion, no new training job or RunPod activation by this audit. LOGOS V3 weights, compatibility and independent evidence not verified here. App packaging and platform qualification remain outside the verified scope.
