# V5 authorized training draft — not launched
Bind the only proposed CPU execution to the actual diagnostic artifact
16967352895 and source artifact 16922420234, with archive and report
SHA-256, exact tokenizer counts and frozen dataset commitments.
Repeat the model preflight and reject mismatched evidence before
optimization. The 30-minute job includes a 25-minute experiment step,
at most 184 updates, two-cycle stagnation stopping, tensor rollback,
and no final holdout inference. Replay evidence after the experiment.
Upload available partial evidence even on failure; partial output is
not a qualified model. GitHub timeout may kill the process before
Python rollback, but the original archive remains immutable.
No automatic retry, GPU or RunPod action. CPU minutes may consume
the account allowance. Runtime is not guaranteed to fit the limit.
The draft branch does not match the workflow trigger or the ordinary
push CI branches. An explicit user authorization and single guarded
push are required. Tests are prepared but not executed by this draft.
