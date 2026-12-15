# Phase 16 — local resource-aware resumable computation

Operator CLI only, not an HTTP endpoint. Uses existing bounded COSMOS and GENESIS tools (linear-system, quadratic-box, uncertainty, ode). No arbitrary programs. Example input: [{"tool":"linear-system","inputs":{"matrix":[["2"]],"vector":["4"]}}].

    python -m super_professeur.titan_compute hardware
    python -m super_professeur.titan_compute submit tasks.json
    python -m super_professeur.titan_compute run JOB_ID --workers 2 --allow-compute
    python -m super_professeur.titan_compute status JOB_ID

One invocation processes one batch of at most 4 independent tasks, limited by CPU affinity, root cgroup v2 quota and estimated available RAM where supported. Default cap 2; missing RAM data falls back to 1; known RAM below 256 MiB refuses computation. These are heuristics, not hard memory/CPU limits. No GPU detection, energy measurement or distributed execution. Spawn-based local process pool for multiple tasks. Platform compatibility requires real testing, particularly Android. The worker budget applies only to this queue, not other application routes/processes.

SQLite persists job and result checksums, task-to-result bindings and fenced 5-minute leases. Reinvoke run to continue after saved batches; interrupted unsaved work is recomputed. Lease expiry prevents stale commits but does not kill a process. No hard wall-clock timeout or guaranteed exactly-once execution. One active queue lease per database; after expiry old computation could overlap. Each batch commits atomically; no partial mid-task checkpoint. Up to 50 jobs and 32 tasks per job. Delete inactive jobs with delete JOB_ID. Trusted local operator only; no per-user API, remote scheduling, GPU provisioning or background daemon. Unit tests cover policy, resume, local multiprocessing, bounds and integrity.
