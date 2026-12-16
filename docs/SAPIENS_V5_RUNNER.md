# V5 stage 09 — guarded CPU runner
Use the immutable V3 mixed-training archive (artifact 16922420234),
not an unqualified V4 candidate. The archive digest and V3 lineage
must match, along with model revision, frozen tensors and adapter
digest. Software audit and tokenizer preparation precede any optimizer.
A preflight-only mode performs a forward pass and tensor snapshot/
restore without optimizer calls. A train mode performs its own
preflight then at most 184 updates, adaptive feedback on corrective
training rows and 56 development observations per checkpoint.
Only historical rows with a valid rejected expression use the
0.25 ranking objective. Each rollback restores actual safetensors
and resets AdamW state. Any failure in optimization restores the
baseline. The final holdout is not evaluated. On success the selected
adapter and all exposure, feedback and selection evidence are saved.
No scheduled or push-triggered experimental workflow is added;
explicit invocation and user authorization are required. The test
fixtures verify contracts, not real model execution. CPU runtime
and tokenizer capacity are not yet measured for V5. A preflight
snapshot restore verifies matching bytes but is not yet a deliberate
perturbation test. Training is not authorized by merging this code.
