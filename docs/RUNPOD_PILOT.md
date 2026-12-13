# RunPod pilot — spending policy

Use the pinned 135M LoRA pilot first; this is not 8B training. Never start the GPU for editing, waiting for CI, or dataset construction.

1. Require passing CPU CI on the exact commit, a scoped operator API key supplied privately via environment, and a stopped unlocked project A40. Confirm balance and reserve in the console.
2. From an independent operator, run python -m super_professeur.runpod_guard POD_ID check --minutes 15.
3. Only when all preparation is ready, run python -m super_professeur.runpod_guard POD_ID start --minutes 15 --confirm-paid-start. The API must confirm a server-side stopAt. If absent, the controller requests a stop. Do not bypass this policy with an unguarded start.
4. Check CUDA, dependencies and pinned checkpoint. Store outputs and cache only on /workspace; use a unique RUN_DIR. Run bash scripts/runpod_pilot.sh. Do not extend the server lease automatically. Process timeout alone does not stop billing.
5. Retrieve the report and logs, then run python -m super_professeur.runpod_guard POD_ID stop and verify EXITED. Stop on any failure or if the lease is too short. The external operator must remain available to intervene.
6. Never publish keys, user data or unvalidated model weights. Stopped disk continues billing; backup before any deletion. No automatic promotion or expansion to 8B.

The guard is a prototype with mocked tests; live API compatibility is unverified. A 15-minute lease allows about $0.15 compute, plus startup/shutdown timing and storage. The policy maximum of 30 minutes is about $0.30 compute plus overhead; it is an estimate, not a billing guarantee. Current ChatGPT RunPod connector cannot set stopAt; no credentials are embedded in this repository. See https://docs.runpod.io/pods/pod-lifecycle.
