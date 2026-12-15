import pytest
from super_professeur.sapiens_resources import Resources,estimate,plan,GIB

def test_weight_estimates():
    assert estimate(7_610_000_000,4)["weights_bytes"]==3_805_000_000
    assert estimate(7_610_000_000,32)["weights_bytes"]==30_440_000_000

def test_small_cpu_local():
    r=plan(Resources(1,8*GIB),140_000_000)
    assert r["recommended_mode"]=="local_cpu_preflight_pass"
    assert r["cpu_threads"]==1
    assert not r["hardware_qualified"]

def test_unknown_memory_blocks():
    assert plan(Resources(8,None),140_000_000)["recommended_mode"]=="blocked_or_unsupported"

def test_large_model_blocks_on_small_device():
    r=plan(Resources(8,4*GIB),7_610_000_000)
    assert not r["cpu_memory_estimate_fits"]
    assert not r["automatic_spend"]

def test_gpu_and_quantization_not_enabled():
    r=plan(Resources(8,64*GIB,24*GIB),7_610_000_000,4)
    assert r["gpu_memory_estimate_fits"]
    assert not r["gpu_runtime_enabled"] and not r["quantization_enabled"]
    assert r["recommended_mode"]=="blocked_or_unsupported"

@pytest.mark.parametrize("args",[(0,4), (10,3),(True,4),(10,True)])
def test_invalid_estimates(args):
    with pytest.raises(ValueError):estimate(*args)

def test_reserve_boundary():
    e=estimate(1000,32,0)["working_bytes"]
    assert not plan(Resources(2,e),1000,32,0)["cpu_memory_estimate_fits"]
