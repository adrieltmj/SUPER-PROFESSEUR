# Phase 17 — optional GPU solver and authenticated remote exchange

titan_gpu.solve(matrix, vector, allow_gpu=True) uses optional installed PyTorch float64 linear solve for dimensions up to 128. CPU by default; CUDA selected only for n>=32, an available CUDA device and at least 512 MiB free VRAM. This is a heuristic, not a speedup or OOM guarantee. CPU residual independently checks backward error; no condition estimate or forward-error guarantee. The existing exact rational solver is unchanged. GPU execution and performance need real hardware tests. No GPU allocation.

For an existing trusted remote machine (including a manually provisioned RunPod instance), set SP_TITAN_EXCHANGE_KEY to the same randomly generated 32-byte or longer hex secret on both hosts via a secure secret mechanism; never commit or send it with bundles. On local host:
    python -m super_professeur.titan_exchange issue tasks.json job.json
Transfer job.json over an independently secured channel. On remote host with the same repository revision:
    python -m super_professeur.titan_exchange run job.json result.json --allow-compute
Transfer result.json back and verify:
    python -m super_professeur.titan_exchange verify job.json result.json

Up to four existing bounded CPU tasks per envelope; HMAC authenticates integrity and binds results to job, not confidential transport or independent correctness. Expiry checked before and after computation, not a hard timeout; clocks must agree. No replay ledger, automatic retry, result import into TITAN queue, remote orchestration, SSH/API connection, provisioning, provider budget enforcement or automatic shutdown. Duplicate executions remain possible. Use only trusted key holders and public/non-sensitive data unless secure transport and storage are independently arranged. No GPU-backed remote tasks in this protocol yet. Tests cover policy, residuals and signed exchange with local CPU tasks. Real CUDA and remote machine execution remain untested.
