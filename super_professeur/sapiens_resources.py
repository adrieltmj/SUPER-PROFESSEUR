"""Conservative local inference preflight; no allocation or cloud calls."""
import argparse
import json
import os
import platform
from pathlib import Path
from dataclasses import dataclass

GIB=1024**3
# Rounded-up parameter estimates, not verified checkpoint sizes.
CPU_PARAMETERS={
    "HuggingFaceTB/SmolLM2-135M-Instruct":140_000_000,
    "HuggingFaceTB/SmolLM2-360M-Instruct":370_000_000,
    "Qwen/Qwen2.5-1.5B-Instruct":1_600_000_000,
    "Qwen/Qwen2.5-Math-1.5B-Instruct":1_600_000_000,
}

@dataclass(frozen=True)
class Resources:
    logical_cpus:int
    available_ram:int|None
    available_vram:int|None=None

    def __post_init__(self):
        if type(self.logical_cpus) is not int or self.logical_cpus<1:
            raise ValueError("Invalid CPU count")
        for v in (self.available_ram,self.available_vram):
            if v is not None and (type(v) is not int or v<0):
                raise ValueError("Invalid memory availability")

def cgroup_available(root=Path("/sys/fs/cgroup")):
    # Check the process cgroup and its ancestors on Linux cgroup v2.
    # An absent/unreadable controller is not proof of unlimited memory.
    try:
        lines=Path("/proc/self/cgroup").read_text().splitlines()
        rel=next(line.split(":",2)[2] for line in lines if line.startswith("0::"))
        path=root.joinpath(rel.lstrip("/")).resolve()
        root=root.resolve()
        if not path.is_relative_to(root):return None
        limits=[]
        for p in (path,*path.parents):
            if not p.is_relative_to(root):break
            try:
                limit=(p/"memory.max").read_text().strip()
                used=int((p/"memory.current").read_text())
                if limit!="max":limits.append(max(0,int(limit)-used))
            except (OSError,ValueError):continue
            if p==root:break
        return min(limits) if limits else None
    except (OSError,ValueError,StopIteration):return None

def available_ram():
    values=[]
    if os.name == 'nt':
        from .sapiens_v7_windows import windows_available_ram
        native = windows_available_ram()
        if native is not None:values.append(native)
    try:
        import psutil
        values.append(int(psutil.virtual_memory().available))
    except (ImportError,OSError,ValueError,AttributeError):pass
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                values.append(int(line.split()[1])*1024)
                break
    except (OSError,ValueError,IndexError):pass
    cgroup=cgroup_available()
    if cgroup is not None:values.append(cgroup)
    return min(values) if values else None

def detect():
    try:cpus=len(os.sched_getaffinity(0))
    except (AttributeError,OSError):cpus=os.cpu_count() or 1
    return Resources(max(1,cpus),available_ram())

def estimate(parameters,weight_bits,kv_bytes=0):
    if type(parameters) is not int or not 1<=parameters<=10**12:raise ValueError("Invalid parameter count")
    if type(weight_bits) is not int or weight_bits not in (4,8,16,32):raise ValueError("Unsupported precision")
    if type(kv_bytes) is not int or not 0<=kv_bytes<=2**44:raise ValueError("Invalid KV allowance")
    weights=(parameters*weight_bits+7)//8
    # Deliberately conservative heuristic, not a measured peak.
    return {"weights_bytes":weights,"working_bytes":2*weights+kv_bytes+GIB,
            "estimate_only":True}

def plan(resources,parameters,weight_bits=32,kv_bytes=512*1024**2):
    e=estimate(parameters,weight_bits,kv_bytes)
    ram=resources.available_ram
    vram=resources.available_vram
    # Leave at least 25% of currently available RAM/VRAM untouched.
    cpu_fit=ram is not None and e["working_bytes"]*4<=ram*3
    gpu_fit=vram is not None and e["working_bytes"]*4<=vram*3
    # Only current CPU FP32 runtime has an implementation here.
    local_cpu_candidate=cpu_fit and weight_bits==32
    return {"estimate":e,"logical_cpus":resources.logical_cpus,"available_ram":ram,
            "available_vram":vram,"cpu_threads":min(2,resources.logical_cpus),
            "cpu_memory_estimate_fits":cpu_fit,"gpu_memory_estimate_fits":gpu_fit,
            "recommended_mode":"local_cpu_preflight_pass" if local_cpu_candidate else "blocked_or_unsupported",
            "hardware_qualified":False,"gpu_runtime_enabled":False,"quantization_enabled":False,
            "remote_execution_authorized":False,"automatic_spend":False,
            "energy_measured":False}

def require_cpu_preflight(model):
    if model not in CPU_PARAMETERS:raise ValueError("Unknown resource profile")
    result=plan(detect(),CPU_PARAMETERS[model])
    if result["recommended_mode"]!="local_cpu_preflight_pass":
        raise RuntimeError("Qualified CPU startup blocked: insufficient or unknown available memory")
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--parameters",type=int,required=True)
    p.add_argument("--weight-bits",type=int,default=32)
    p.add_argument("--available-vram-mib",type=int,help="Operator measurement; not detected by this program")
    p.add_argument("--kv-mib",type=int,default=512)
    a=p.parse_args()
    r=detect()
    if a.available_vram_mib is not None:r=Resources(r.logical_cpus,r.available_ram,a.available_vram_mib*1024**2)
    result=plan(r,a.parameters,a.weight_bits,a.kv_mib*1024**2)
    result["platform"]=platform.system()
    print(json.dumps(result,indent=2))
    return 0 if result["recommended_mode"]=="local_cpu_preflight_pass" else 1

if __name__=="__main__":raise SystemExit(main())
