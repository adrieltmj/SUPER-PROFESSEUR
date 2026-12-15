# Corrective hardware preflight
Run python -m super_professeur.sapiens_resources --parameters 7610000000 --weight-bits 4 for a hypothetical LOGOS weight estimate. It is not a supported runtime.
The detector uses CPU affinity where available and MemAvailable on Linux/Android,
optional psutil (including Windows/macOS when installed), and readable cgroup v2
memory headroom. Missing RAM evidence blocks qualified CPU startup. cgroup v1,
container mount namespaces and all device drivers are not fully covered.
The estimate is twice theoretical weight bytes plus a KV allowance (default
512 MiB) and 1 GiB working overhead; 25% of available memory remains reserved.
It is an engineering heuristic, not a measured upper bound: actual memory,
dtype, loading peaks and context requirements depend on architecture and runtime.
VRAM is an optional operator-supplied measurement. No GPU or quantization
backend is enabled. The current allowlisted CPU qualified path requires
preflight before loading with downloads disabled. Existing experimental CPU
training and inference settings stay unchanged for reproducibility.
Thread count is a recommendation capped at two; this module does not set it.
No network calls, cloud start, automatic spending or energy measurements.
Device benchmarks, actual LOGOS architecture, real VRAM detection, thermal
tests and runtime enforcement remain required for platform qualification.
