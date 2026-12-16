# Controlled V4 model preflight
Prepared workflow on draft/v4-model-preflight only. Does not run from
this branch. A separately authorized push on the exact diagnostic
branch and exact authorization commit message is required.
Single CPU job, hard 15-minute job timeout, no training command, no
RunPod activation. Downloads the existing V3 artifact and immutable
base revision. Runs the five targeted tests and one bounded forward
pass without an optimizer. Records the evidence as a private artifact.
Dependencies match the previous successful V3 experiment. GitHub
Actions usage may count against the account quota. Actual runtime,
availability and cost are not guaranteed. No authorization inferred
from a generic request to continue development.
