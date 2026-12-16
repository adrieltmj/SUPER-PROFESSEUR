# V6 preflight hardening (stage 09)
No model execution in this change. Separate explicitly confirmed CPU
preflight performs pinned archive audit, real tokenizer checks, forward
pass, deliberate adapter perturbation and exact restoration, full 76-case
baseline generation, and timing. No optimizer is constructed. A report
with a verified canonical SHA-256 is mandatory before training; runtime,
tokenizer, base, archive provenance and baseline must match. The timing
screen rejects budgets that cannot even fit the evaluations and setup.
It is necessary but not sufficient: optimization can still exceed budget.
CLI uses an independent multiprocessing parent timeout in addition to
the worker watchdog. Forced kill can interrupt cleanup; immutable source
archives and baseline snapshots remain the recovery reference. No retries.
Direct internal function calls are not a security boundary. A future
authorized job must also set a job timeout, keep incomplete evidence
unqualified and verify actual report provenance. No training workflow
or preflight workflow is enabled here. Tests use synthetic reports only.

Baseline observations are compared against the approved preflight before
any optimizer update in either arm. Supervisor timeout and worker-failure
branches are tested with simulated processes; this is not a real timeout trial.
