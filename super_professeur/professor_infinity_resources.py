"""T. INFINITY 191–192: local, dependency-free resource probe and conservative policy.

GPU visibility is not proof of runtime support. No subprocess, network, or
automatic remote allocation; no identifiers or hardware serial numbers.
"""
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import platform
import sys

MIB = 1024 ** 2

def _read(path):
    try:
        return Path(path).read_text(encoding="ascii").strip()
    except (OSError, UnicodeError):
        return ""

def _positive(text):
    try:
        n = int(text)
        return n if 0 < n < 2**60 else None
    except (ValueError, TypeError):
        return None

def _memory_linux():
    fields = {}
    for line in _read("/proc/meminfo").splitlines():
        key, sep, val = line.partition(":")
        if sep and val.split() and key in {"MemTotal", "MemAvailable"}:
            n = _positive(val.split()[0])
            if n:
                fields[key] = n * 1024
    return fields.get("MemTotal"), fields.get("MemAvailable")

def _memory_native():
    if sys.platform.startswith("win"):
        import ctypes
        class Status(ctypes.Structure):
            _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32)] + [
                (name, ctypes.c_uint64) for name in
                ("total", "available", "page_total", "page_available",
                 "virtual_total", "virtual_available", "extended")]
        s = Status()
        s.length = ctypes.sizeof(s)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)):
            return int(s.total), int(s.available)
        return None, None
    if sys.platform.startswith("linux") or sys.platform == "android":
        total, available = _memory_linux()
        if total:
            return total, available
    if sys.platform == "darwin":
        import ctypes
        libc = ctypes.CDLL(None)
        val = ctypes.c_uint64()
        size = ctypes.c_size_t(ctypes.sizeof(val))
        if libc.sysctlbyname(b"hw.memsize", ctypes.byref(val),
                             ctypes.byref(size), None, 0) == 0:
            return int(val.value), None
        return None, None
    try:
        return os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE"), None
    except (AttributeError, OSError, ValueError):
        return None, None

def _cgroup_root():
    # Only the conventional mount is probed; do not overclaim container coverage.
    return Path("/sys/fs/cgroup")

def _cpu_limit(root):
    limits = []
    fields = _read(root / "cpu.max").split()
    if len(fields) == 2:
        quota, period = map(_positive, fields)
        if quota and period:
            limits.append(max(1, quota // period))
    quota = _positive(_read(root / "cpu/cpu.cfs_quota_us"))
    period = _positive(_read(root / "cpu/cpu.cfs_period_us"))
    if quota and period:
        limits.append(max(1, quota // period))
    return min(limits) if limits else None

def _memory_limit(root):
    limits = []
    for limit, usage in [
        ("memory.max", "memory.current"),
        ("memory/memory.limit_in_bytes", "memory/memory.usage_in_bytes"),
    ]:
        cap = _positive(_read(root / limit))
        raw = _read(root / usage)
        used = _positive(raw)
        if raw == "0":
            used = 0
        if cap:
            limits.append((cap, None if used is None else max(0, cap-used)))
    return limits

@dataclass(frozen=True)
class Hardware:
    system: str
    architecture: str
    logical_cpus: int
    usable_cpus: int
    total_ram_bytes: int | None
    available_ram_bytes: int | None
    accelerator_hint: str

def probe():
    logical = max(1, os.cpu_count() or 1)
    usable = logical
    try:
        usable = min(usable, max(1, len(os.sched_getaffinity(0))))
    except (AttributeError, OSError):
        pass
    root = _cgroup_root()
    limit = _cpu_limit(root)
    if limit:
        usable = min(usable, limit)
    try:
        total, available = _memory_native()
    except (OSError, AttributeError, ValueError):
        total, available = None, None
    total = total if total and total > 0 else None
    available = available if available is not None and available >= 0 else None
    for cap, free in _memory_limit(root):
        total = min(total, cap) if total is not None else cap
        if free is not None:
            available = min(available, free) if available is not None else free
    if total is not None and available is not None:
        available = min(total, available)
    android = sys.platform == "android" or hasattr(sys, "getandroidapilevel")
    android = android or bool(os.environ.get("TERMUX_VERSION"))
    system = "Android" if android else platform.system()
    hint = "not_detected"
    if Path("/dev/nvidiactl").exists():
        hint = "nvidia_device_unverified"
    elif Path("/dev/dri/renderD128").exists():
        hint = "render_device_unverified"
    elif system == "Darwin" and platform.machine().lower() in {"arm64", "aarch64"}:
        hint = "apple_silicon_unverified"
    return Hardware(system, platform.machine(), logical, usable, total, available, hint)

def plan(hardware: Hardware, mode="balanced"):
    if mode not in {"eco", "balanced", "performance"}:
        raise ValueError("invalid resource mode")
    if hardware.usable_cpus < 1:
        raise ValueError("invalid CPU count")
    # Unknown available RAM defaults to single-worker, low resource profile.
    free = hardware.available_ram_bytes
    total = hardware.total_ram_bytes
    if free is not None and free < 0 or total is not None and total <= 0:
        raise ValueError("invalid memory")
    if free is not None and total is not None:
        free = min(free, total)
    reserve = max(256*MIB, (total or 0)//5)
    usable = max(0, (free or 0)-reserve)
    fraction = {"eco": 2, "balanced": 3, "performance": 4}[mode]
    budget = usable * fraction // 5
    cpu_cap = max(1, hardware.usable_cpus - 1)
    mode_cap = {"eco": 2, "balanced": 4, "performance": 8}[mode]
    workers = min(cpu_cap, mode_cap, max(1, budget // (256*MIB)))
    profile = "minimal" if budget < 512*MIB else "standard" if budget < 2048*MIB else "high"
    return {
        "mode": mode, "profile": profile, "cpu_workers_cap": workers,
        "suggested_memory_budget_bytes": budget,
        "heavy_tasks_allowed": budget >= 512*MIB,
        "gpu_enabled": False, "gpu_reason": "runtime_not_verified",
        "remote_enabled": False, "network_required": False,
        "memory_available_known": free is not None,
        "advisory_only": True,
    }

def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("eco", "balanced", "performance"), default="balanced")
    args = parser.parse_args()
    hardware = probe()
    print(json.dumps({"hardware": asdict(hardware), "policy": plan(hardware, args.mode)},
                     indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
