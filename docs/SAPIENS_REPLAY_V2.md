# Matched V2 error replay experiment
Run explicitly with python -m super_professeur.sapiens_replay_v2 --allow-download --output NEW_DIRECTORY.
The shared V2 adapter first learns 384 examples (96 steps), then is diagnosed on training rows only.
A maximum of 96 distinct observed errors (24 extra steps) are chosen by family/language round robin.
A seeded random control repeats the same number of canonical rows in the same family/language positions.
Both arms restart from the identical shared adapter snapshot with a fresh optimizer and the same seed.
Only canonical targets are used, never raw model outputs or holdout answers. Provider failures block the experiment.
The report records overlapping selected/control IDs, because random selection can also repeat errors.
Matched examples and optimizer steps do not imply identical token counts or exact FLOPs.
Validation, transfer and paired robustness are scored separately; require 75% accuracy each, 18 robust groups,
no regression against the shared checkpoint, no aggregate decline against control and a strict transfer gain.
Public synthetic diagnostics are not independent evidence. One seed is not statistical confirmation.
No model promotion, paid machine or training run is triggered by this commit.
