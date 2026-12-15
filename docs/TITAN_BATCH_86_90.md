# Phases 86–90: resource-aware execution

86: startup detects CPU affinity, cgroup v2, available RAM and platform through existing hardware probe. Optional explicit Torch CUDA probe; no NPU backend.
87: conservative worker and estimated memory budgets, CPU or CUDA candidate recommendation; no enforced operating-system resource cap, automatic model selection or tested GPU acceleration.
88: existing HMAC authenticated offline exchange extended by a local transactional reservation ledger, cached authenticated results and refusal of reserved/failed jobs until expiry. No remote transport, encryption, distributed scheduler or exactly-once guarantee across separate databases. Operator-only; existing direct exchange remains available.
89: eco/balanced/performance policies restrict parallelism and task counts. No battery sensor, power measurement or verified energy reduction.
90: deterministic offline scientific calculation and LOGOS teaching without external requests or model weights. Does not provide a general offline neural assistant; optional existing loopback model needs separately installed weights. No automatic downloads.

No GPU provisioned, paid compute, main merge or final build. Tests cover memory policies, replay resistance on one persistent database and offline teaching.
