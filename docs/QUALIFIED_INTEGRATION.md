# CH10 — Qualified integration pilot

The default API remains unchanged. The router is a local Python integration prototype, not a deployed production service.

An independent operator must verify provenance of the base checkpoint and adapter, the actual inference runs, benchmark custody, human review, and device capacity. The model bundle manifest binds the adapter SHA-256, evaluation evidence SHA-256, candidate report SHA-256, pinned base revision, rank, alpha and review. Store the trusted manifest digest separately from the candidate bundle; never accept a digest supplied by an untrusted candidate. A digest does not prove the identity or independence of a reviewer, or authenticate inference execution.

The CH09 numeric gate is recomputed from raw records. Review approval must cover scientific correctness, pedagogy, uncertainty, safety, reproducibility, semantic overlap and provenance. The operator must also verify that the baseline available for rollback is the intended prior provider and that the device can hold both models. The pilot does not measure RAM availability or enforce an inference deadline.

QualifiedRouter(baseline) starts with the previous provider. Explicit async activate(manifest, trusted_digest, evidence, adapter_path) verifies the bundle, loads only the pinned, locally cached SmolLM2-135M checkpoint and checked safetensors bytes, checks tensor keys, shapes, types and finite values, and runs two operational smoke tests before switching. The loader needs optional torch, transformers and safetensors installed locally. No download is authorized. No automatic promotion or training occurs. The actual model may fail the smoke tests; rejection is intentional.

Rollback is explicit or occurs on candidate ProviderError; restarting also starts on baseline. The pilot serializes requests and switches in memory only. It does not provide persistent rollback, a production sandbox, Android APK integration or universal model compatibility. Tests using fake providers or bytes are not model qualification. Production integration remains blocked until real evidence, actual model loading, independent review, resource tests and API/device validation are complete.
