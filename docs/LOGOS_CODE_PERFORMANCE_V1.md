# LOGOS PERFORMANCE ENGINE V1

Local trusted Python microbenchmarks: repeated alternating timings, median/min/max, configurable regression threshold, correctness and input-mutation checks, and a separate tracemalloc measurement. Python allocation peaks are not total RSS or GPU memory. Timing results are host-dependent; this is not an optimizer or an independent model evaluation. No model-generated code may be executed through this module. Callables must be trusted and bounded; no process isolation or timeout is enforced.

Reproduce: PYTHONPATH=tools python -m pytest -q tests/test_logos_code_performance.py

Local CPU result: 17 passed, 0 failed. Tested source Git blob e654b3138117f6f2ebaaf66e760196c43e73789d; test Git blob 38a0671c113c4b7bcb28da479194881f906e2283. Neural integration, isolated execution and cross-platform qualification remain pending. No GPU training.
