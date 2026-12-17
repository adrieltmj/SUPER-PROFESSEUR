"""Local profiling for trusted deterministic Python functions only.
Never run model-generated or untrusted code in this process.
"""
import copy
import math
import statistics
import time
import tracemalloc


def summarize(samples):
    if not 3 <= len(samples) <= 101 or any(not math.isfinite(x) or x <= 0 for x in samples):
        raise ValueError('invalid timing samples')
    return {'median_ns': statistics.median(samples), 'min_ns': min(samples),
            'max_ns': max(samples), 'count': len(samples)}


def compare_samples(baseline, candidate, max_regression=0.10):
    if not math.isfinite(max_regression) or not 0 <= max_regression <= 1:
        raise ValueError('invalid regression tolerance')
    if len(baseline) != len(candidate):
        raise ValueError('unpaired sample counts')
    a, b = summarize(baseline), summarize(candidate)
    ratio = b['median_ns'] / a['median_ns']
    return {'baseline': a, 'candidate': b, 'time_ratio': ratio,
            'speedup': 1 / ratio, 'within_tolerance': ratio <= 1 + max_regression}


def checked_call(fn, args, expected):
    values = copy.deepcopy(args)
    result = fn(*values)
    if result != expected or values != args:
        raise ValueError('incorrect result or mutated input')
    return result


def benchmark_trusted(baseline, candidate, cases, *, repeats=9, max_regression=0.10):
    """Compare reference implementations on equal inputs; copying is outside timing.

    Callables must be trusted, bounded, deterministic and side-effect-free.
    This is not a sandbox and cannot enforce a timeout on a callable.
    """
    if type(repeats) is not int or not 3 <= repeats <= 101 or not 1 <= len(cases) <= 100:
        raise ValueError('invalid benchmark size')
    if not math.isfinite(max_regression) or not 0 <= max_regression <= 1:
        raise ValueError('invalid regression tolerance')
    if tracemalloc.is_tracing():
        raise RuntimeError('existing memory tracing session')
    reports = []
    for args, expected in cases:
        for fn in (baseline, candidate):
            checked_call(fn, args, expected)
        samples = [[], []]
        for i in range(repeats):
            for index in ((0, 1) if i % 2 == 0 else (1, 0)):
                fn = (baseline, candidate)[index]
                values = copy.deepcopy(args)
                start = time.perf_counter_ns()
                result = fn(*values)
                elapsed = max(1, time.perf_counter_ns() - start)
                if result != expected or values != args:
                    raise ValueError('incorrect result or mutated input')
                samples[index].append(elapsed)
        peaks = []
        for fn in (baseline, candidate):
            values = copy.deepcopy(args)
            tracemalloc.start()
            try:
                result = fn(*values)
                _, peak = tracemalloc.get_traced_memory()
            finally:
                tracemalloc.stop()
            if result != expected or values != args:
                raise ValueError('incorrect result or mutated input')
            peaks.append(peak)
        report = compare_samples(*samples, max_regression=max_regression)
        report['python_peak_bytes'] = {'baseline': peaks[0], 'candidate': peaks[1]}
        reports.append(report)
    return {'cases': reports, 'correctness_checked': True,
            'timing_gate_passed': all(r['within_tolerance'] for r in reports),
            'qualified': False, 'scope': 'local trusted Python microbenchmark'}
