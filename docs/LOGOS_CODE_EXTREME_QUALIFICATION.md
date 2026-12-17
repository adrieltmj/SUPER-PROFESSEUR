# LOGOS CODE EXTREME — qualification plan
Target: advanced software engineering comparable only on identical measured tasks to GPT-6.3 Astra / Claude Fable 5.2. No claim of parity. Keep scientific LOGOS V2 and V1 adapters immutable; code specialization uses separate candidate and regression gates.

| Phase | Work | Evidence required |
|---|---|---|
| 01 | Python/SQL core, algorithms and repair | Executable reference, mutation tests, disjoint data partitions |
| 02 | TypeScript/JS, Rust, C/C++, Java/Kotlin, Go, Bash | Real compiler/interpreter tests, idioms and dependency handling |
| 03 | Data structures, complexity, numerical computing | Differential tests, property tests, resource budgets |
| 04 | Repository understanding and dependency graphs | Locate definitions, callers, cross-file changes, reproducible retrieval |
| 05 | Debugging and regression repair | Reproduce issue, failing test first, minimal patch, no regression |
| 06 | Full-stack/mobile/desktop and scientific applications | Multi-file projects, build/test artifacts, integration and accessibility |
| 07 | Databases, APIs, concurrency, distributed systems | Transaction tests, race/failure injection, API contract checks |
| 08 | Secure software and dependency maintenance | Defensive linting, static checks, secret detection, least privilege |
| 09 | Tool-use orchestration and long tasks | Read-only by default, bounded planning, sandbox, explicit approvals, rollback |
| 10 | Performance, profiling and code migration | Behavioral equivalence, measured latency/memory, platform checks |
| 11 | Licensed corpus, SFT and verified feedback | Source/license ledger, deduplication and contamination audit, independent splits |
| 12 | External qualification and promotion | Paired baseline/candidate, independent tasks, regression checks, cost and failure logs |

Evaluation: report pass@1 with sample size and uncertainty, exact test suite/environment versions, task success, regression rates, budget and tool access. Use external repository tasks, program creation and code migration, with fresh private tasks to mitigate public benchmark contamination; SWE-bench Verified is useful for historical comparison but not sufficient for frontier claims. Compare models only with matching tasks, tools and budgets. Do not infer competence from loss or synthetic exercise count.

Execution security: no model-generated code in the training process or host. Run only in separate ephemeral sandbox with network disabled, no secrets, minimal permissions, explicit resource/time bounds and no host mounts. User approval for paid compute, deployment and external writes. No automatic promotion or overwrite of scientific checkpoints.

Initial proposal (not scores): 90% local reference-task pass rate, 80% unseen internal tasks, zero critical safety-gate failures, and no material regression on independent scientific tests. Thresholds must be reviewed against task difficulty and confidence intervals. Build from small validated pilots; expand with original, licensed and auditable examples rather than copying proprietary model outputs. Initial synthetic corpus is not a frontier benchmark.

Phase 01 generator: tools/logos_code_extreme_v1.py. 400 original synthetic prompt instances across 8 families, 300 train/60 validation/40 held-out; Python/SQLite. Reference and mutant tests are local trusted code only. No training yet.
