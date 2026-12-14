import pytest
from super_professeur import professor_infinity_resources as r

def hardware(cpus=8, total=8192, free=4096, hint="not_detected"):
    return r.Hardware("Linux", "x86_64", cpus, cpus, total*r.MIB if total is not None else None,
                      free*r.MIB if free is not None else None, hint)

@pytest.mark.parametrize("mode", ["eco", "balanced", "performance"])
def test_unknown_memory_is_conservative(mode):
    p=r.plan(hardware(free=None), mode)
    assert p["cpu_workers_cap"]==1
    assert p["suggested_memory_budget_bytes"]==0
    assert not p["heavy_tasks_allowed"]
    assert not p["memory_available_known"]

def test_modes_are_monotonic_and_leave_reserve():
    h=hardware()
    plans=[r.plan(h,m) for m in ["eco","balanced","performance"]]
    assert [p["suggested_memory_budget_bytes"] for p in plans] == sorted(p["suggested_memory_budget_bytes"] for p in plans)
    assert plans[-1]["suggested_memory_budget_bytes"] < h.available_ram_bytes
    assert plans[-1]["cpu_workers_cap"] <= h.usable_cpus-1

@pytest.mark.parametrize("free", [0, 128, 256])
def test_low_ram_never_allows_heavy_tasks(free):
    p=r.plan(hardware(free=free), "performance")
    assert not p["heavy_tasks_allowed"]
    assert p["cpu_workers_cap"]==1

@pytest.mark.parametrize("hint", ["nvidia_device_unverified","render_device_unverified","apple_silicon_unverified"])
def test_gpu_hint_cannot_enable_remote_or_gpu(hint):
    p=r.plan(hardware(hint=hint))
    assert not p["gpu_enabled"] and not p["remote_enabled"]
    assert not p["network_required"] and p["advisory_only"]

def test_single_core():
    assert r.plan(hardware(cpus=1))["cpu_workers_cap"]==1

def test_bad_mode():
    with pytest.raises(ValueError):
        r.plan(hardware(), "unbounded")

def test_cgroup_v2(tmp_path):
    (tmp_path/"cpu.max").write_text("150000 100000")
    (tmp_path/"memory.max").write_text("1073741824")
    (tmp_path/"memory.current").write_text("536870912")
    assert r._cpu_limit(tmp_path)==1
    assert r._memory_limit(tmp_path)==[(1073741824,536870912)]

def test_cgroup_v1(tmp_path):
    (tmp_path/"cpu").mkdir()
    (tmp_path/"memory").mkdir()
    (tmp_path/"cpu/cpu.cfs_quota_us").write_text("200000")
    (tmp_path/"cpu/cpu.cfs_period_us").write_text("100000")
    (tmp_path/"memory/memory.limit_in_bytes").write_text("1024")
    (tmp_path/"memory/memory.usage_in_bytes").write_text("2048")
    assert r._cpu_limit(tmp_path)==2
    assert r._memory_limit(tmp_path)==[(1024,0)]

def test_cgroup_missing_or_unlimited(tmp_path):
    (tmp_path/"cpu.max").write_text("max 100000")
    (tmp_path/"memory.max").write_text("max")
    assert r._cpu_limit(tmp_path) is None
    assert r._memory_limit(tmp_path)==[]

def test_real_host_smoke():
    h=r.probe()
    assert 1 <= h.usable_cpus <= h.logical_cpus
    assert not r.plan(h)["gpu_enabled"]
