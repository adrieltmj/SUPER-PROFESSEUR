# Prepared V6 CPU-only diagnostic
This draft does not run on its preparation branch. Activation requires
a separate, explicitly authorized operation on the exact diagnostic branch
and commit message. Do not activate in preparation. One GitHub-hosted CPU
job, total timeout 30 min, diagnostic step 20 min, no retry. No RunPod,
no optimizer, no training, no final held-out scoring. Dependencies match
the historical V5 CPU workflow; installation and real model compatibility
are not yet tested by this draft. The two immutable artifact ZIPs are
checked against their pinned SHA-256. The preflight evaluates 76 baseline
responses, tests perturbation/restore and measures latency. The report
is replayed and its canonical digest saved. A timing rejection or timeout
is a failed diagnostic, not permission to train. Partial artifacts are not
approved. Check artifact availability and GitHub Actions quota before
activation. No automatic promotion.