import json
import pytest
from super_professeur import professor_infinity_benchmark as b
from super_professeur.professor_infinity_resources import Hardware, MIB

@pytest.fixture(autouse=True)
def resource_fixture(monkeypatch):
    monkeypatch.setattr(b.resources,"probe",lambda:Hardware(
        "Linux","x86_64",8,8,8192*MIB,4096*MIB,"not_detected"))

def test_real_workloads_correctness():
    for fn in b.WORKLOADS.values():
        fn()

@pytest.mark.parametrize("workers",[1,2])
def test_report(workers):
    r=b.benchmark(iterations=3,workers=workers,warmup=1)
    assert r["workers"]==workers and r["total_errors"]==0
    assert set(r["workloads"])=={"arithmetic","geometry","statistics"}
    for v in r["workloads"].values():
        assert v["operations"]==3 and v["errors"]==0
        assert 0<=v["p50_ms"]<=v["p95_ms"]<=v["max_ms"]
        assert v["operations_per_second"]>0
    assert not r["rss_measured"] and not r["http_measured"] and not r["gpu_measured"]

@pytest.mark.parametrize("kwargs",[
    {"iterations":0},{"iterations":1001},{"iterations":True},{"workers":0},
    {"workers":8},{"workers":9},{"warmup":11},{"trace_memory":1}])
def test_resource_bounds(kwargs):
    with pytest.raises(ValueError):
        b.benchmark(**kwargs)

def test_nearest_rank_percentile():
    samples=[(float(i),True) for i in range(1,21)]
    result=b._summarize(samples,2)
    assert result["p50_ms"]==10.5 and result["p95_ms"]==19
    assert result["operations_per_second"]==10

def test_incorrect_results_counted(monkeypatch):
    def invalid():
        raise ArithmeticError("incorrect")
    monkeypatch.setattr(b,"WORKLOADS",{"invalid":invalid})
    r=b.benchmark(iterations=2,warmup=0)
    assert r["total_errors"]==2
    with pytest.raises(ArithmeticError):
        b.benchmark(iterations=1,warmup=1)

def test_memory_trace():
    r=b.benchmark(iterations=1,warmup=0,trace_memory=True)
    assert r["python_peak_traced_bytes"]>0 and not r["rss_measured"]
    assert not b.tracemalloc.is_tracing()

def test_memory_trace_preserves_existing_owner():
    b.tracemalloc.start()
    try:
        with pytest.raises(RuntimeError):
            b.benchmark(iterations=1,warmup=0,trace_memory=True)
        assert b.tracemalloc.is_tracing()
    finally:
        b.tracemalloc.stop()

def test_cli(capsys):
    assert b.main(["--iterations","1","--warmup","0"])==0
    assert json.loads(capsys.readouterr().out)["passed"]

def test_cli_threshold_failure(monkeypatch,capsys):
    monkeypatch.setattr(b,"benchmark",lambda **kw:{"total_errors":0,
        "workloads":{"sample":{"p95_ms":10.0}}})
    assert b.main(["--max-p95-ms","1"])==1
    assert not json.loads(capsys.readouterr().out)["passed"]
