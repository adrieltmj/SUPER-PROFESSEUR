# SAPIENS V2 — execution decision and historical diagnostic

## Verified historical evidence (2026-12-13)

GitHub run 49077520265, artifact 16661470220.
Archive SHA-256 (matched against workflow log):
96641c166d276564ebec60702f30472434bec5183d368d990666752b0db2e2f5
Adapter file SHA-256:
f1c0af13c99ebcc523f49dd34d97b672ebb77a1fdf083f1f88cf00aa69f442fd

Reported raw-record counts, not a new inference run:
- Validation: 29/48 correct, 16 wrong valid plans, 3 invalid.
- Transfer: 12/48 correct, 29 wrong valid plans, 7 invalid.
- Validation families: sum 8/8, difference 8/8, product 0/8, share 4/8, inventory 5/8, discount 4/8.
- Transfer families: two_lots 0/24, rate_then_add 12/24.
- Validation English 18/24, French 11/24; transfer English 12/24, French 0/24.

The original V1 pilot is unqualified. Archive integrity is not proof of independent semantic review. Historical evaluation outputs and answers must not be used as training examples. These aggregate observations motivate further development only.

## Software preflight

Commit 400f82876a194769e0ccc84a994721f619e1f645 passed Foundation tests run 49540639162 on Python 3.11, 3.12, 3.13 and Docker. Python 3.12: 538 passed, one warning. The optional neural execution has not run for V2.

## Operator procedure

1. Verify the selected commit and successful CI. Keep V1 adapter and report separate and immutable. Verify the adapter bytes against the above SHA-256.
2. Use an authorized CPU environment with the pinned SmolLM2-135M-Instruct checkpoint and neural dependencies already installed. Confirm available RAM, storage, time and spending allowance before starting. No RunPod launch is implied.
3. For a local cached model, explicitly execute:
   `python -m super_professeur.sapiens_training_v2 --execute --output experimental-v2`
   Add --allow-download only if separately authorized. Preserve logs and output even if the quality gate rejects the model.
4. The fixed experiment contains 448 training examples, 112 optimization steps and 288 before/after inference calls across 144 development/retention examples. Enforce a host-level execution deadline; this module does not enforce a wall-clock or cloud budget.
5. Compute the V2 adapter SHA-256, then use sapiens_adapter_comparison with --execute, --v1, --v1-sha256, --v2, --v2-sha256 and --output to compare both adapters on 192 identical examples each (384 inference calls).
6. Inspect per-family and language failures, and differentiate format improvements from arithmetic success. Do not retry blindly or tune on the same evaluation cases. Independent evaluation requires new externally curated questions, genuine review and provenance verification.

No automatic promotion, no deployment, no new training launched by this document.
