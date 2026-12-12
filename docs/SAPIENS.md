# SAPIENS — acceptance ledger

Do not advance a program merely because interfaces exist. Ten criteria from the master roadmap:
1. Language model integration: local adapter and contract tested with fake transport; real model inference pending.
2. Reasoning: deterministic allowlisted tools, dependency execution and failure propagation; bounded baseline.
3. Context: user-owned topic/domain context, persistence and deletion; long conversation semantics pending.
4. Multidisciplinary reasoning: mathematics, propositional logic, four physical models and retrieval combined in a typed plan; no general expert reasoning claim.
5. Mathematics: exact rational arithmetic, linear equations, 2x2 systems and descriptive statistics.
6. Logic: exhaustive bounded propositional entailment, counterexample and inconsistent premises distinction.
7. Decomposition: dependency DAG and six-stage template; model-generated typed proposal implemented; live semantic quality pending.
8. Planning: typed plans execute with explicit dependencies and resource limits; model-generated typed proposal implemented; real-world goal planning pending.
9. Multi-model routing: see provider implementation and tests; live multi-model comparison pending.
10. Evaluation: eight fixed smoke tasks, plus automated regression tests; external held-out, live model and pedagogical evaluation pending.

Completion means a declared, measurable scope and actual successful checks. No percentage of general intelligence is inferred. Live-model and semantic planning requirements cannot be waived by unit tests. Continue SAPIENS until these gates are verified, then ALEXANDRIA.

## Interfaces
POST /v1/sapiens/reason with {"steps":[{"id":"a","tool":"arithmetic","inputs":{"operation":"add","a":"1/3","b":"1/6"}}]}. Up to 12 steps; inputs may refer to a declared dependency scalar by {"$ref":"a.result"}. Unknown or failed dependencies block dependent execution. No arbitrary code or network. POST /v1/sapiens/decompose returns a generic template, not a synthesized executable plan. Context CRUD under /v1/sapiens/contexts; GET /v1/sapiens/contexts/{id}/teach uses saved topic/domain. Do not store sensitive data. Context does not imply an LLM has conversational memory. Run python -m super_professeur.sapiens_benchmark for a fixed regression report. Real-world accuracy remains unmeasured.

## Multi-model configuration and live diagnostic
SP_LOCAL_MODEL and optional SP_LOCAL_MODEL_FALLBACK select one or two existing local Ollama models; no automatic downloads or paid API. Ordered fallback only on expected provider errors; responses remain unverified drafts. Two concurrent router operations are allowed per process; a timed-out worker may remain active until the HTTP timeout. GET /v1/sapiens/benchmark returns the fixed baseline report. Run `python -m super_professeur.sapiens_live MODEL [FALLBACK] --allow-local-inference` on an operator-controlled host with models already installed. It tests four fixed live prompts, not an external independent benchmark. No real model run is asserted by mock tests. Model accuracy, semantic decomposition and independent held-out evaluation must be validated before declaring SAPIENS complete.

## Optional model-generated plan
POST /v1/sapiens/model-plan with topic returns an unverified structured proposal when the local model is configured. The parser rejects unknown tools, cycles and invalid envelopes. Tool input semantics are checked by the separate reasoning executor if the user explicitly submits a plan. No automatic execution, no arbitrary tools, and no evidence of semantic quality until real-model trials. The operator must verify a suggested plan before use.

## Real CPU acceptance workflow (0.5.1)
The separate SAPIENS real CPU inference workflow downloads two allowlisted public SmolLM2 instruction checkpoints (135M and 360M) on standard GitHub runners. The operator can also run the diagnostic with a cached immutable revision. The checkpoint revision and actual parameter count are recorded; remote model code is disabled and safetensors required. No user data, GPU rental, training or paid inference. Reports distinguish actual inference completion from correct answers and correct plans; an inference green job alone is NOT a quality pass. Generated numeric tasks are reproducible from a seed but not an independent held-out benchmark. Both checkpoints are experimental baselines, not candidates for expert scientific teaching. Any failed capability remains open. See https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct and https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct.
