# Phase 22 — qualification protocol

Run the free local corpus check:
    python -m super_professeur.sapiens_qualification check

All canonical answers are regraded; numeric-masked prompt skeletons flag surface overlap across training and held-out sets. The overlap is a diagnostic, not a semantic leakage guarantee. Shared templates are expected in validation. No independent benchmark yet.

On an authorized machine, add --tokenizer --allow-download --volume /workspace for the actual tokenizer and resource preflight. Optional --budget-input budget.json accepts hourly_rate, maximum_cost, train_seconds_per_step, evaluation_seconds_per_case, setup_minutes, all operator-supplied decimal strings. Cost covers compute only with 25% buffer, not a provider-enforced cap; obtain actual rates and measurements before use. No market prices assumed.

    python -m super_professeur.sapiens_gpu_smoke --output /workspace/smoke-v1 --allow-download --allow-compute

Separate BF16 LoRA smoke runner: all tokenizer lengths checked, one actual optimizer update across four training examples (one per source), finite loss, adapter hash change, checkpoint checksum and reload equality. Reports measured step duration and PyTorch peak allocated memory for the small update, not total VRAM or representative full-run timing. Does not execute evaluation generation or QLoRA smoke. No automatic deployment. Actual execution requires authorized GPU; not run in foundation tests.

After a full unified pilot: python -m super_professeur.sapiens_qualification inspect /workspace/unified-pilot
Checks identity, baseline, all epoch manifests and weights hashes, optimizer step counts and recomputed paired quality. Trusted local artifact directory; not signed proof of execution. No external benchmark or large-scale training clearance. Tests use synthetic data and policy functions; no provider provisioning, payments or app compilation.
