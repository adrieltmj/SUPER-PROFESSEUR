# SAPIENS V2 observed results and V3 development

## V2 evidence recovered on 2026-12-15

RunPod c2uo3qeg1wm237, source cb0c41c9dd53a20e774e41dc883a6037e1afcaa7.
CPU LoRA against HuggingFaceTB/SmolLM2-135M-Instruct revision 12fd25f77366fa6b3b4b768ec3050bf629380bac.
448 examples, 112 optimizer steps, 460800 trained parameters, 134515008 frozen.
Adapter parameters changed; frozen base digests matched.

| Development split | Before | After |
|---|---:|---:|
| V2 validation | 0/48 | 36/48 |
| V2 structural transfer | 0/48 | 0/48 |
| Historical V1 validation (retention diagnostic) | 0/48 | 20/48 |

Training loss first step 2.132150173187256, final step 0.0010929855052381754.
These are individual training batch losses, not evidence of generalization.
Gate failed transfer threshold and gain; no qualification or promotion.
The V1 and V2 development splits differ; these numbers do not establish a paired V1/V2 comparison.

Persistent paths under /workspace/v2-session:
- experimental-v2/experimental_adapter.safetensors, 1855408 bytes,
  SHA-256 22d7f0925856abb1242a0831abc03754f0fa9ebcd1525193c23269db5dcb66b2
- experimental-v2/report.json, 109661 bytes,
  SHA-256 376495bd20d154a3e4453f5e1cfa3384a0e63e3882de541dd2d91f268dade18c
- checkpoint-before-post-evaluation.safetensors, 1855408 bytes,
  SHA-256 1568e32c2f298a293fa76167a2025f63efb2d9bd8597b4e868c2d2ed65edcc87

Files were inspected on the pod, not downloaded or independently backed up.
The two adapter files have distinct file hashes; metadata order may explain this, but tensor equality has not been established.
Pod stopped with persistent volume retained. Storage billing can continue.

## V3 experimental design

V2's training family structure and fixed quantity order motivate a targeted
hypothesis: contrastive prompts and varied quantity positions may improve
semantic composition. This is not a diagnosis established by a causal experiment.

Retain 448 V2 training rows, add 256 rows in 128 contrast pairs.
Build 96 fresh validation rows in 48 pairs and 48 fresh structural-transfer rows.
Historical V1/V2 evaluation questions are excluded from training exactly;
semantic similarity is not ruled out. New data is public synthetic development
data, not an independent blind assessment.

Next: verify generated corpus and contrast integrity, implement pairwise and
subgroup evaluation, then compare V2 and V3 on the same frozen questions.
Use independent semantic review and a separate frozen qualification corpus
before release. No cloud training or compilation is authorized by this document.
