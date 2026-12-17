import pytest
import tracemalloc
from logos_code_performance import summarize, compare_samples, benchmark_trusted


def test_summary():
    assert summarize([9, 1, 4]) == {'median_ns': 4, 'min_ns': 1, 'max_ns': 9, 'count': 3}


def test_speedup():
    r = compare_samples([20, 20, 20], [10, 10, 10])
    assert r['speedup'] == 2 and r['within_tolerance']


def test_regression():
    assert not compare_samples([10]*3, [12]*3)['within_tolerance']


@pytest.mark.parametrize('samples', [[], [1, 2], [1, 2, 0], [1, 2, float('nan')], [1, 2, float('inf')]])
def test_invalid_samples(samples):
    with pytest.raises(ValueError): summarize(samples)


def test_unpaired():
    with pytest.raises(ValueError): compare_samples([1]*3, [1]*4)


def test_tolerance():
    with pytest.raises(ValueError): compare_samples([1]*3, [1]*3, -0.1)


def test_correctness():
    with pytest.raises(ValueError): benchmark_trusted(sum, len, [(([2, 3],), 5)])


def test_mutation():
    def mut(x):
        x.append(0)
        return sum(x)
    args = ([2, 3],)
    with pytest.raises(ValueError): benchmark_trusted(sum, mut, [(args, 5)])
    assert args == ([2, 3],)


def test_benchmark():
    r = benchmark_trusted(sum, sum, [(([1, 2, 3],), 6)], repeats=3)
    assert r['correctness_checked'] and not r['qualified']
    assert r['cases'][0]['candidate']['count'] == 3
    assert r['cases'][0]['python_peak_bytes']['candidate'] >= 0


def test_existing_tracing():
    tracemalloc.start()
    try:
        with pytest.raises(RuntimeError): benchmark_trusted(sum, sum, [(([1],), 1)])
        assert tracemalloc.is_tracing()
    finally: tracemalloc.stop()


@pytest.mark.parametrize('repeats', [2, 102, True])
def test_bounds(repeats):
    with pytest.raises(ValueError): benchmark_trusted(sum, sum, [(([1],), 1)], repeats=repeats)
