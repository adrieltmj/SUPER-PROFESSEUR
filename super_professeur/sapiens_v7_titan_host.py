"""Conservative host admission policy. No model loading or remote execution."""
from pathlib import Path
import re
import time
from threading import Lock
from dataclasses import dataclass

MIB = 1024**2


def quota_cpus(root=Path('/sys/fs/cgroup'), membership=Path('/proc/self/cgroup')):
    """Return the tightest readable cgroup v2 CPU quota, in whole CPUs."""
    try:
        rel = next(s.split(':', 2)[2] for s in membership.read_text().splitlines() if s.startswith('0::'))
        root = root.resolve()
        p = (root / rel.lstrip('/')).resolve()
        if not p.is_relative_to(root):
            return None
        values = []
        for node in (p, *p.parents):
            if not node.is_relative_to(root):
                break
            try:
                quota, period = (node / 'cpu.max').read_text().split()
                if quota != 'max' and int(quota) > 0 and int(period) > 0:
                    values.append(max(1, int(quota) // int(period)))
            except (OSError, ValueError):
                pass
        return min(values) if values else None
    except (OSError, ValueError, StopIteration):
        return None


def gpu_inventory(root=Path('/sys/class/drm')):
    """Read driver-exposed PCI vendor and VRAM; never initialize a GPU."""
    found = []
    for card in sorted(root.glob('card*'))[:64]:
        if not re.fullmatch(r'card[0-9]+', card.name):
            continue
        try:
            vendor = (card / 'device/vendor').read_text().strip().lower()
        except OSError:
            continue
        if not re.fullmatch(r'0x[0-9a-f]{4}', vendor):
            continue
        memory = {}
        for key, filename in [('total_bytes', 'mem_info_vram_total'), ('used_bytes', 'mem_info_vram_used')]:
            try:
                value = int((card / 'device' / filename).read_text())
                if 0 <= value <= 2**50:
                    memory[key] = value
            except (OSError, ValueError):
                pass
        total, used = memory.get('total_bytes'), memory.get('used_bytes')
        found.append({'vendor': vendor, 'vram_total_bytes': total,
                      'vram_available_bytes': total-used if total is not None and used is not None and used <= total else None})
    return found


@dataclass(frozen=True)
class Profile:
    cpus: int
    available_ram: int | None
    concurrent: int
    per_peer: int


def profile(cpus, ram):
    cpus = cpus if type(cpus) is int and 1 <= cpus <= 65536 else 1
    ram = ram if type(ram) is int and ram >= 0 else None
    # These are HTTP admission budgets, not estimates of model capacity.
    n = 1 if ram is None or ram < 512*MIB else min(16, cpus*2, max(1, ram//(256*MIB)))
    return Profile(cpus, ram, n, max(1, min(4, n//2)))


def host_profile():
    from .sapiens_resources import detect
    r = detect()
    quota = quota_cpus()
    return profile(min(r.logical_cpus, quota) if quota is not None else r.logical_cpus, r.available_ram)


class CachedProfile:
    def __init__(self, probe=host_profile, clock=time.monotonic, ttl=2):
        self.probe, self.clock, self.ttl = probe, clock, ttl
        self.value, self.until = profile(1, None), float('-inf')
        self.lock = Lock()

    def __call__(self):
        with self.lock:
            now = self.clock()
            if now >= self.until:
                try:
                    p = self.probe()
                    if not isinstance(p, Profile):
                        raise ValueError('invalid profile')
                    self.value = profile(p.cpus, p.available_ram)
                except Exception:
                    self.value = profile(1, None)
                self.until = now + self.ttl
            return self.value



def build_titan_router(current_user, limit, profiles, inventory=gpu_inventory):
    from dataclasses import asdict
    from fastapi import APIRouter, Depends, Request, HTTPException, Query
    router = APIRouter()

    @router.get('/v1/titan/resources')
    def resources(request: Request, user=Depends(current_user)):
        limit(request, 'titan_resources')
        return {'host': asdict(profiles()), 'gpu_driver_inventory': inventory(),
                'scope': 'server_host_not_client', 'gpu_runtime_enabled': False,
                'hardware_qualified': False, 'automatic_spend': False,
                'remote_execution_authorized': False}

    @router.get('/v1/titan/gpu/preflight')
    def accelerator(request: Request, model: str = Query(max_length=100),
                    weight_bits: int = Query(default=16), user=Depends(current_user)):
        from .sapiens_v7_gpu_plan import gpu_preflight
        limit(request, 'titan_gpu_preflight')
        try:
            return gpu_preflight(model, inventory(), weight_bits)
        except ValueError:
            raise HTTPException(422, 'Invalid accelerator profile')

    @router.get('/v1/titan/mobile/status')
    def mobile(request: Request, user=Depends(current_user)):
        from .sapiens_v7_mobile import policy, read_state
        limit(request, 'titan_mobile_status')
        return policy(read_state())

    return router
