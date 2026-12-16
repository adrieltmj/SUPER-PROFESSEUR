# V6-R1 inactive experimental workflow
Draft only. Branch does not match the trigger. TRAINING_ENABLED remains False.
No training activation is authorized by this commit. The exact future branch and
commit message, first run attempt and closed-by-default code lock are independent
guards, not protection against arbitrary repository editors. Job timeout is 30
minutes, including setup and upload. Runtime cap is at most 1380 seconds, reduced
if necessary to leave three minutes for replay/upload. Equal arm time ceilings
are calculated after model setup, never exceed 840 seconds, and reject insufficient
time for two baseline/checkpoint evaluations plus a margin. This does not promise
completion or equal optimizer counts. Partial or timed-out jobs cannot qualify.
Both arms preserve the R1 corpus, schedule, 24 updates maximum, and strict
retention gate. Offline verification replays journals and checks actual F32 tensor
bytes and selected checkpoints. No held-out final evaluation or promotion.
The authorized workflow must later be activated by a separate exact commit, with
a reviewed lock change only on that branch. No rerun. No RunPod. CPU dependency
versions match the diagnostic; if environment identity changes, training aborts.
CI here is software-only; real gradients and runtime remain unverified.
