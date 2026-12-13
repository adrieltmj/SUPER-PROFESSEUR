# SAPIENS NEURAL PREPARATION IV — foundation candidate

Preparation III Foundation run 49118195738: 929 passed, three skipped, one warning; all four jobs successful, GENESIS 32/32, retrieval gates and Academy browser smoke passed. Main unchanged.

Candidate: Qwen/Qwen3-4B-Instruct-2507, publisher-reported 4.0B parameters, 36 layers, 32 query / 8 KV heads, 262144 native context, non-thinking instruction model, Apache-2.0 model card. It already underwent pretraining and post-training. Choose a mature dense instruction model with structured generation as a **candidate**, not a measured winner. Smaller Qwen3-1.7B is a possible resource-constrained alternative; no automatic substitution. The 135M historical contrastive objective was rejected, and will not be repeated unchanged.

Official sources reviewed:
- https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507
- https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/tree/main
- https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/commit/cdbee75f17c01a7cc42f958dc650907174af0554
- https://huggingface.co/Qwen/Qwen3-1.7B

Pin model and tokenizer to cdbee75f17c01a7cc42f958dc650907174af0554 (tokenizer update on 2025-09-17), not floating main or historical checkpoint trees. Exact 12-file root allowlist, safetensors only for weights, no remote code, no pickle optimizer states, no automatic download. Current publisher tree is about 8.06 GB; actual local file hashes and license content must be checked in Preparation V. No model download performed. Proposed one-epoch BF16 LoRA pilot, rank 8 alpha 16 q/v, batch 1 accumulation 8, learning rate 1e-4, seed 20261213, max sequence 2048 and generation 768, no silent truncation, completion-only SFT on structured tool calls. New learning objective, distinct from historical A/B selection. This configuration remains provisional until tokenization, gradient, memory and restart tests. These small datasets do not constitute broad pretraining; do not claim 4B trained by this project. Weight-only approximate 8 GB BF16, 16 GB FP32, 2 GB raw 4-bit; runtime overhead extra. Provisional single GPU 24 GiB, host RAM 32 GiB, free disk 30 GiB. No resource allocated or price assumed. QLoRA is a separate configuration requiring validation if needed.

Run: python -m super_professeur.sapiens_foundation_candidate --output model-candidate.json. Configuration checksum and strict equality validation; no execution authority. No rights changes, no model weight updates, no paid resources or merge. Corpus rights, independent suite and real preflight remain blockers. CI pending. Next: reproducible environment, safe artifact acquisition and resource preflight.
