# V4 integration audit — software only
Audit corrections: validate checkpoint metadata, size, expected SHA-256
and finite tensors; reject existing snapshot outputs; bind final replay
to original preflight commitments; avoid an ambiguous seating-capacity
scenario. New no-model preflight command:
    python -m super_professeur.sapiens_v4_audit
No model download, inference, optimizer or paid GPU is needed for this
command. Optional tensor rollback tests require torch and safetensors.
The combined audit branch is intended for CI only. Main promotion
remains conditional on successful checks. Final independent scientific
review and actual learning performance remain unverified.
