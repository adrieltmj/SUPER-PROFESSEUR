# Phase 23 — execution readiness

The tokenizer workflow downloads only the previously pinned public model tokenizer on a GitHub-hosted CPU runner, installs the project and checks dependencies. It runs real tokenization for the full 3,024-row canonical corpus, checks target validity and length limits, and exports token-audit.json. This uses GitHub Actions compute, not RunPod; no model weights, gradients or GPU allocation in this workflow. Workflow runtime is bounded to ten minutes, success must be verified from Actions.

On an explicitly authorized existing RunPod machine with a persistent volume and compatible dependencies:
1. Check out this exact development revision. Do not overwrite previous training artifacts.
2. Run python -m super_professeur.sapiens_execution audit --output /workspace/token-audit-v1.json --allow-download
3. Run python -m super_professeur.sapiens_gpu_smoke --output /workspace/smoke-v1 --allow-download --allow-compute
4. Measure actual evaluation generation timing separately; supply the provider hourly rate and maximum authorized compute cost.
5. Run python -m super_professeur.sapiens_execution plan --audit /workspace/token-audit-v1.json --smoke /workspace/smoke-v1/smoke.json --hourly-rate RATE --maximum-cost CAP --evaluation-seconds-per-case SECONDS --output /workspace/pilot-plan-v1.json

The plan checks matching token encodings, corpus hashes, configuration, transformer version and smoke evidence. A negative budget projection exits nonzero. It is a planning command, not a hard provider budget lock or mandatory gate on other legacy training entrypoints. Single smoke timing may not represent full training. No QLoRA qualification, actual external benchmark, verified remote execution, automatic GPU start/stop or deployment. No secret values should be stored in reports. Existing checkpoint directories remain untouched. Full training remains an explicitly authorized separate action.

## Phase 24 correction

The phase-23 CPU tokenizer audit installed Transformers successfully but failed when rendering the chat template because Jinja2 was missing (run 49465269052). Both CPU and GPU dependency manifests now share requirements-tokenizer.txt with the observed Transformers/tokenizers/Hub versions and an explicit Jinja2 dependency. This is a partial dependency pin, not a fully hashed environment lock. Install with python -m pip install . -r requirements-gpu.txt on the selected CUDA image. The audit now reports the split, source, example ID and token lengths for over-budget examples without truncating them. Do not interpret this patch as a passed tokenizer audit; verify the new CI run. No prior checkpoints, RunPod state or training weights are changed.
