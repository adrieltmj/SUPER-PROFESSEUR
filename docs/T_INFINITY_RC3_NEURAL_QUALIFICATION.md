# RC3 — neural qualification protocol

LOGOS V3 is an experimental LoRA adapter on pinned Qwen2.5-7B-Instruct. It is not a general intelligence certification. The historical recovery evidence in docs/evidence/logos-v3-recovery.json records 6/24 strict correct before and 16/24 after on a small internal pilot, with all six initially correct cases retained. The reserved subset was 4/12 before and 9/12 after. The recovery report describes exact checkpoint restoration; it is not a fresh independent examination. No new neural performance result is claimed here.

## Read-only preflight

```sh
python -m super_professeur.professor_infinity_neural_preflight
python -m pytest -q tests/test_professor_infinity_neural_preflight.py
```

On an already available, operator-approved machine with a local pinned adapter, optionally pass --adapter PATH and --gpu-probe. The latter inspects existing CUDA hardware, never provisions a machine. Preflight checks installed dependency metadata, pinned adapter manifest and file hashes, and hints for one BF16 CUDA device with at least 20 GiB free VRAM. It cannot prove imports are compatible, cached base weights match, or inference fits in memory.

## Remaining execution gates

1. Use a separate reviewed neural environment with torch, transformers, peft, safetensors and accelerate. Run local small-model CPU tests and device-placement checks without downloading a base model. These fixture tests may update temporary synthetic weights; never treat them as training the production adapter.
2. With explicit operator authorization and an existing verified local cache, perform the existing G6 integration test using LOGOS_V3_G6_CONFIRM and LOGOS_V3_G6_ADAPTER. VerifiedV3.load checks base and adapter parameter digests and freezes parameters. The test only validates service behavior, not teaching accuracy.
3. Conduct an independently held-out blinded examination using the existing examiner protocol; commit questions and grading criteria before inference, keep answer keys off the inference machine, measure correctness, abstention, retention and limitations separately by domain and language.
4. Record exact commit, artifacts, dependency versions, hardware, resource limits and results. Review failures before any promotion or additional training.

No new GPU lease, package installation, checkpoint loading, neural training, inference or independent examination has been performed by this change. Publication and model promotion remain blocked pending actual evidence.
