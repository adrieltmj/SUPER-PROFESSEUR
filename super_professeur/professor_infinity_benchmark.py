"""T. INFINITY 197: bounded local CPU benchmarks with correctness checks.

No HTTP load, GPU, paid services or network. Thread concurrency measures
contention, not parallel CPU scaling. Python allocation tracing is optional
and measured separately from the timed workload; it is not total RSS.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import math
from statistics import median
from time import perf_counter
import tracemalloc

from . import professor_infinity_resources as resources
from . import professor_workspace_math as arithmetic
from . import professor_workspace_3d as geometry
from . import professor_workspace_data as data

def _arithmetic():
    result = arithmetic.calculate("3/4", "add", "1/6")
    if result["value"] != "11/12" or not result["exact"]:
        raise ArithmeticError("Incorrect arithmetic result")

def _geometry():
    result = geometry.solid("sphere", ["24"])
    if (len(result["vertices"]) != 266 or len(result["faces"]) != 288
            or result["volume_pi_factor_mm3"] != "2304"):
        raise ArithmeticError("Incorrect mesh result")

def _statistics():
    result = data.analyze([[str(i), "=X*2"] for i in range(1, 101)])
    if (result["x"]["count"] != 100 or result["regression"]["slope"] != 2
            or result["regression"]["intercept"] != 0):
        raise ArithmeticError("Incorrect regression result")

WORKLOADS = {"arithmetic": _arithmetic, "geometry": _geometry, "statistics": _statistics}

def _integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("Invalid benchmark limit")
    return value

def _measure(fn):
    start = perf_counter()
    try:
        fn()
        ok = True
    except Exception:
        ok = False
    return (perf_counter() - start) * 1000, ok

def _summarize(samples, elapsed):
    ordered = sorted(t for t, _ in samples)
    count = len(samples)
    return {"operations": count, "errors": sum(not ok for _, ok in samples),
            "p50_ms": median(ordered), "p95_ms": ordered[math.ceil(count*.95)-1],
            "max_ms": ordered[-1], "elapsed_seconds": elapsed,
            "operations_per_second": count/elapsed if elapsed > 0 else None}

def benchmark(*, iterations=30, workers=1, warmup=2, trace_memory=False):
    _integer(iterations, 1, 1000)
    _integer(workers, 1, 8)
    _integer(warmup, 0, 10)
    if type(trace_memory) is not bool:
        raise ValueError("Invalid memory trace flag")
    hardware = resources.probe()
    cap = resources.plan(hardware)["cpu_workers_cap"]
    if workers > cap:
        raise ValueError("Requested workers exceed local resource policy")
    results = {}
    for name, fn in WORKLOADS.items():
        for _ in range(warmup):
            fn()  # Refuse to benchmark a broken warmup.
        with ThreadPoolExecutor(max_workers=workers) as pool:
            start = perf_counter()
            samples = list(pool.map(_measure, [fn]*iterations))
            elapsed = perf_counter()-start
        results[name] = _summarize(samples, elapsed)
    memory = None
    if trace_memory:
        if tracemalloc.is_tracing():
            raise RuntimeError("Allocation tracing already active")
        tracemalloc.start()
        try:
            for fn in WORKLOADS.values():
                fn()
            _, memory = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
    return {"schema_version": 1, "scope": "local_cpu_functions",
            "system": hardware.system, "architecture": hardware.architecture,
            "workers": workers, "worker_cap": cap, "iterations_per_workload": iterations,
            "warmup_per_workload": warmup, "workloads": results,
            "total_errors": sum(r["errors"] for r in results.values()),
            "python_peak_traced_bytes": memory, "rss_measured": False,
            "http_measured": False, "gpu_measured": False,
            "latency_includes_queue_wait": False}

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iterations",type=int,default=30)
    parser.add_argument("--workers",type=int,default=1)
    parser.add_argument("--warmup",type=int,default=2)
    parser.add_argument("--trace-memory",action="store_true")
    parser.add_argument("--max-p95-ms",type=float,default=None)
    args = parser.parse_args(argv)
    if args.max_p95_ms is not None and (not math.isfinite(args.max_p95_ms) or args.max_p95_ms<=0):
        parser.error("p95 limit must be positive and finite")
    try:
        result = benchmark(iterations=args.iterations, workers=args.workers,
                           warmup=args.warmup, trace_memory=args.trace_memory)
    except ValueError as exc:
        parser.error(str(exc))
    result["p95_limit_ms"] = args.max_p95_ms
    result["passed"] = result["total_errors"] == 0 and (
        args.max_p95_ms is None or all(r["p95_ms"]<=args.max_p95_ms for r in result["workloads"].values()))
    print(json.dumps(result,sort_keys=True,indent=2,allow_nan=False))
    return 0 if result["passed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
