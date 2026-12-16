# V6 stage 07 — architecture comparison
Candidates: SmolLM2 135M (base and retained V3 adapter), 360M and 1.7B
instruct base checkpoints. Official model cards:
https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct
https://huggingface.co/HuggingFaceTB/SmolLM2-1.7B-Instruct
Larger candidates require explicit immutable revision pins before use.
Nominal parameter counts give weight-only estimates, not actual memory,
Android compatibility or speed. Compare the same 56 development cases
and 20 reformatted method probes; no final holdout scoring. Freeze CPU
configuration, precision, decoding, context/output limits, and record
weight/tokenizer/environment hashes and measured elapsed time, peak RSS
and output tokens. Compare unadapted models separately from adaptation.
Even same-family models can differ in pretraining; no causal size claim.
Pareto comparison preserves quality, critical errors, speed and memory,
without automatic promotion. Report validation is not measurement: a future
authorized runner must independently compute hashes, enforce token limits
and record real telemetry. No downloads, inference, training or paid GPU.
