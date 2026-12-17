"""Recompute frozen answers from structured parameters, without model access.

Run python tools/athena_reference_check.py BENCHMARK_0911.zip. This does not
validate translation quality, infer parameters from text or certify a model.
"""
import argparse
from collections import Counter
from fractions import Fraction
from io import BytesIO
from itertools import accumulate, product
import json
from pathlib import Path
from zipfile import ZipFile

if __package__:
    from .athena_receipt import BENCH, check_suite, pinned, require
else:
    from athena_receipt import BENCH, check_suite, pinned, require


def solve(family, params):
    if family == "inclusion_exclusion":
        n, a, b = params
        return sum(x % a == 0 or x % b == 0 for x in range(1, n + 1))
    if family == "resistive_network":
        series, left, right = params
        return series + 1 / (Fraction(1, left) + Fraction(1, right))
    if family == "neutralization":
        vol1, conc1, vol2, conc2 = params
        return Fraction(vol1, 1000) * conc1 - Fraction(vol2, 1000) * conc2
    if family == "conditional_dice":
        sides, limit, divisor = params
        sums = [a + b for a, b in product(range(1, sides + 1), repeat=2) if a + b >= limit]
        return Fraction(sum(s % divisor == 0 for s in sums), len(sums))
    if family == "lru_cache":
        capacity, accesses = params
        last = {}
        misses = 0
        for i, key in enumerate(accesses):
            # A hit requires fewer than capacity distinct intervening keys.
            if key not in last or len(set(accesses[last[key]+1:i])) >= capacity:
                misses += 1
            last[key] = i
        return misses
    if family == "weighted_median":
        values, weights = params
        require(len(values) == len(weights) and all(w > 0 for w in weights), "bad sample")
        ordered = sorted(zip(values, weights))
        cumulative = list(accumulate(w for _, w in ordered))
        n = cumulative[-1]
        def select(rank):
            return next(v for (v, _), count in zip(ordered, cumulative) if count > rank)
        return Fraction(select((n - 1) // 2) + select(n // 2), 2)
    if family == "finite_logic":
        size, cardinality, query = params
        require(0 <= cardinality <= size and query in (0, 1), "bad set problem")
        # Fix A by symmetry, then enumerate all admissible B and C.
        a = (1 << cardinality) - 1
        for b in range(1 << size):
            if a & b != a:
                continue
            for c in range(1 << size):
                if not b & c and (a & c if query == 0 else b.bit_count() != cardinality):
                    return "NO"
        return "YES"
    if family == "missing_measurement":
        mass, value, speed_known = params
        require(speed_known in (0, 1), "unknown measurement type")
        return Fraction(mass, 2) * value**2 if speed_known else "UNKNOWN"
    raise ValueError("unsupported family")


def verify(rows):
    pairs = check_suite(rows, set())
    counts = Counter(row["family"] for row in rows)
    require(len(counts) == 8 and set(counts.values()) == {24}, "family imbalance")
    for row in rows:
        require(str(solve(row["family"], row["parameters"])) == row["expected"],
                "reference mismatch")
    return dict(references_checked=len(rows), distinct_pairs=pairs, families=len(counts),
                inference_executed=False, qualification_pass=False, training_authorized=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("benchmark", type=Path)
    with ZipFile(BytesIO(pinned(parser.parse_args().benchmark, BENCH))) as archive:
        print(json.dumps(verify(json.loads(archive.read("bridge/suite.json"))), indent=2))
