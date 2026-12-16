# V6-R1 CPU diagnostic — inactive preparation
Prerequisite: all four CI jobs for fefa3501fbd391a60df6b99b153a54e7fb5ef381
must pass. Do not merge or activate the diagnostic before this gate.
This draft branch is not the trigger branch. A separate explicit user
authorization is required to create the activation commit and branch.
One GitHub-hosted CPU job, 30-minute maximum including dependency setup,
20-minute diagnostic step, run_attempt == 1, no RunPod and no training.
Uses the same pinned V3/V5 source archives as the historical diagnostic.
The runner selects the reinforced plan and distinct PREFLIGHT-V6-R1
confirmation, checks actual tokenizer, source tensors, forward pass,
restoration and 76 baseline responses. Replays the report with the R1
commitment; old V6 reports cannot approve it. Incomplete or failed
artifacts never authorize training. R1 training remains disabled.
This draft is a preparation only, not evidence of successful execution.
