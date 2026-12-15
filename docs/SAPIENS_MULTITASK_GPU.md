# Phase 21 — unified GPU readiness

Separate experimental runner, using the previously pinned SmolLM2-135M-Instruct model only; the old arithmetic runner and registry are unchanged. Install the existing requirements-gpu.txt and appropriate PyTorch build on an already authorized machine. Audit first:
    python -m super_professeur.sapiens_multitask_gpu audit --allow-download

The audit loads only the tokenizer, checks all 3,024 examples, rejects truncation and records per-source token lengths, supervised tokens and training encoding hash. It is not a measured GPU memory or cost benchmark. No downloaded tokenizer or actual audit is included in foundation CI.

On a manually provisioned single BF16 CUDA GPU, after audit:
    python -m super_professeur.sapiens_multitask_gpu train --mode lora --batch 4 --epochs 1 --output /workspace/unified-pilot --allow-download --allow-training

2,016 supervised rows only, 504 validation and 504 transfer outputs before and after. No replay weighting yet. At batch 4, 504 optimizer updates per epoch; generation up to 256 new tokens per evaluation case, 1024 total context budget. Completion-only labels, no evaluation gradient. Fixed stateless SGD, q/v rank 8, 1–3 epochs. Optional QLoRA NF4, no remote code, safe weights. Six GiB free VRAM and ten GiB disk minimum heuristics, BF16 required; no guarantee against OOM. Full baseline plus evaluation may dominate time. No price or elapsed time measured; use measured pilot rate and authorized provider rate before budgeting.

Exclusive artifact directory, baseline digest, corpus/token encoding/config/environment identity, adapter safetensors checkpoints each epoch. Resume with same arguments and --resume-epoch N (latest only); interrupted unsaved epoch is recomputed. Resume is not guaranteed bitwise deterministic. If interrupted before the first checkpoint, use a new output directory. Checkpoints use the existing replay_sha256 field to store the unified corpus hash; not compatible with the old arithmetic-only registry. Final internal gate requires >=75% correct per source on both splits, no lost correct cases and no source regression. No independent benchmark, semantic contamination clearance or automatic promotion. Real GPU execution and tokenizer audit remain required; tests use fake tokenization and grading, not actual model execution. No paid resource provisioning.
