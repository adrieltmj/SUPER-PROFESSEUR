"""Bounded synthetic CPU comparison; never promotes a neural configuration."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
from statistics import median
import time

WORKLOAD = 'sha256-4x64k-128-v1'


def _task(i):
    block = bytes([i])*65536
    h = hashlib.sha256()
    for _ in range(128):
        h.update(block)
    return h.hexdigest()


def _sample(workers):
    start = time.perf_counter_ns()
    cpu = time.process_time_ns()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        values = list(pool.map(_task, range(4)))
    return {'wall_ns': max(1, time.perf_counter_ns()-start),
            'process_cpu_ns': max(0, time.process_time_ns()-cpu),
            'digest': hashlib.sha256(''.join(values).encode('ascii')).hexdigest()}


def compare(pairs):
    """Compare matched observations; reject invalid data, not just slow results."""
    if not isinstance(pairs, list) or not 5 <= len(pairs) <= 15:
        raise ValueError('Invalid paired sample count')
    digest = None
    times = [[], []]
    cpus = [[], []]
    for pair in pairs:
        if not isinstance(pair, list) or len(pair) != 2:
            raise ValueError('Invalid pair')
        for i, sample in enumerate(pair):
            if (not isinstance(sample, dict) or set(sample) != {'wall_ns','process_cpu_ns','digest'}
                    or type(sample['wall_ns']) is not int or not 1 <= sample['wall_ns'] <= 120*10**9
                    or type(sample['process_cpu_ns']) is not int or not 0 <= sample['process_cpu_ns'] <= 240*10**9
                    or not isinstance(sample['digest'], str) or len(sample['digest']) != 64
                    or any(c not in '0123456789abcdef' for c in sample['digest'])):
                raise ValueError('Invalid sample')
            if digest is None:
                digest = sample['digest']
            if sample['digest'] != digest:
                raise ValueError('Workload results differ')
            times[i].append(sample['wall_ns'])
            cpus[i].append(sample['process_cpu_ns'])
    base, candidate = map(median, times)
    wins = sum(b*9 >= c*10 for b,c in zip(*times))
    # Require a >=10% paired improvement on >=80% of rounds and no worst-case regression >10%.
    supported = candidate*10 <= base*9 and wins*5 >= len(pairs)*4 and max(times[1])*10 <= max(times[0])*11
    return {'workload': WORKLOAD, 'pairs': len(pairs), 'digest': digest,
            'baseline_median_wall_ns': base, 'candidate_median_wall_ns': candidate,
            'baseline_median_process_cpu_ns': median(cpus[0]), 'candidate_median_process_cpu_ns': median(cpus[1]),
            'baseline_max_wall_ns': max(times[0]), 'candidate_max_wall_ns': max(times[1]),
            'paired_wins': wins, 'synthetic_candidate_supported': supported,
            'automatic_promotion': False, 'neural_performance_measured': False, 'energy_measured': False}


def run_benchmark(*, authorized=False, rounds=7, sample=None, lease=None, guard=None, resources=None):
    if authorized is not True:
        raise ValueError('Explicit local benchmark authorization required')
    if type(rounds) is not int or not 5 <= rounds <= 15:
        raise ValueError('Invalid round count')
    if resources is None:
        from .sapiens_v7_titan_host import host_profile
        resources = host_profile
    if lease is None:
        from .sapiens_v7_host_lease import host_lease
        lease = host_lease
    if guard is None:
        from .sapiens_v7_thermal_guard import THERMAL_GUARD
        guard = THERMAL_GUARD.check
    sample = _sample if sample is None else sample
    def check():
        p = resources()
        if p.cpus < 2 or p.available_ram is None or p.available_ram < 512*1024**2:
            raise RuntimeError('Insufficient benchmark resources')
        if guard()['state'] != 'normal':
            raise RuntimeError('Thermal benchmark admission refused')
    with lease():
        check()
        # Alternate order to reduce systematic warm-up bias; retain fixed pair order.
        pairs = []
        for r in range(rounds):
            pair = [None, None]
            for workers in ((1,2) if r%2==0 else (2,1)):
                check()
                pair[workers-1] = sample(workers)
            pairs.append(pair)
        check()
        report = compare(pairs)
    return {'report': report, 'samples': pairs, 'baseline_workers': 1, 'candidate_workers': 2}
