"""Conservative per-batch admission and explicit local accelerator qualification."""
import math
import threading
import time
import multiprocessing
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from .science import digest
from .titan_compute import hardware,validate_tasks,execute
from .titan_gpu import solve

MIB=1024**2
GIB=1024**3

def recommend(info,mode="balanced"):
    if mode not in ("eco","balanced","performance") or not isinstance(info,dict) or type(info.get("cpu_budget")) is not int or info["cpu_budget"]<1:
        raise ValueError("Invalid hardware policy")
    ram=info.get("available_ram_bytes")
    if ram is not None and (type(ram) is not int or ram<0):raise ValueError("Invalid available RAM")
    reserve=None if ram is None else max(256*MIB,ram//2)
    budget=0 if ram is None else max(0,ram-reserve)
    worker_bytes=256*MIB
    workers=min(info["cpu_budget"],{"eco":1,"balanced":2,"performance":4}[mode],budget//worker_bytes)
    data={"mode":mode,"cpu_workers":workers,"estimated_bytes_per_worker":worker_bytes,
          "available_ram_bytes":ram,"reserved_headroom_bytes":reserve,"estimated_batch_budget_bytes":budget,
          "new_batch_allowed":workers>0,"automatic_gpu_enabled":False,"automatic_npu_enabled":False,
          "unknown_ram_policy":"deny_new_parallel_batch","hard_memory_limit_enforced":False,
          "resource_scope":"process_local_estimates"}
    return data|{"report_sha256":digest(data)}

class Admission:
    """Process-local reservation, not an OS quota or distributed lock."""
    def __init__(self):
        self.lock=threading.Lock();self.reserved=0;self.workers=0
    @contextmanager
    def claim(self,policy,workers):
        if type(workers) is not int or not 1<=workers<=policy["cpu_workers"]:raise ValueError("Worker budget unavailable")
        required=workers*policy["estimated_bytes_per_worker"]
        with self.lock:
            if self.reserved+required>policy["estimated_batch_budget_bytes"] or self.workers+workers>policy["cpu_workers"]:
                raise ValueError("Local estimated resource budget exhausted")
            self.reserved+=required;self.workers+=workers
        try:yield
        finally:
            with self.lock:self.reserved-=required;self.workers-=workers

ADMISSION=Admission()

def batch(tasks,mode="balanced",*,allow_compute=False,probe=hardware,admission=ADMISSION):
    if allow_compute is not True:raise ValueError("Explicit compute authorization required")
    tasks=validate_tasks(tasks);policy=recommend(probe(),mode)
    workers=min(policy["cpu_workers"],len(tasks))
    if workers==0:return {"status":"resource_budget_unavailable","results":[],"policy":policy}
    start=time.perf_counter()
    with admission.claim(policy,workers):
        if workers==1:out=[execute(t) for t in tasks]
        else:
            with ProcessPoolExecutor(max_workers=workers,mp_context=multiprocessing.get_context("spawn")) as pool:
                out=list(pool.map(execute,tasks))
    data={"status":"completed" if all(r["status"]=="success" for r in out) else "completed_with_errors",
          "results":[{"ordinal":i,"task_sha256":digest(t),**r} for i,(t,r) in enumerate(zip(tasks,out))],
          "workers":workers,"elapsed_seconds":time.perf_counter()-start,"policy":policy,
          "speedup_measured":False,"hard_timeout_enforced":False,"network_used":False}
    return data|{"report_sha256":digest(data)}

def gpu_reference(dimension=32,*,allow_gpu=False):
    if allow_gpu is not True:raise ValueError("Explicit GPU authorization required")
    if type(dimension) is not int or not 32<=dimension<=128:raise ValueError("Dimension must be 32–128")
    # Manufactured solution x=1, diagonally dominant symmetric tridiagonal matrix.
    A=[["4" if i==j else "-1" if abs(i-j)==1 else "0" for j in range(dimension)] for i in range(dimension)]
    b=[str(3 if i in (0,dimension-1) else 2) for i in range(dimension)]
    cpu=solve(A,b,allow_gpu=False);candidate=solve(A,b,allow_gpu=True)
    error=max(abs(x-1) for x in candidate["solution"])
    agreement=max(abs(x-y) for x,y in zip(cpu["solution"],candidate["solution"]))
    qualified=candidate["device"].startswith("cuda:") and candidate["residual_threshold_passed"] and cpu["residual_threshold_passed"] and error<=1e-9 and agreement<=1e-9
    data={"dimension":dimension,"cpu_device":cpu["device"],"candidate_device":candidate["device"],
          "candidate_reference_error":error,"cpu_agreement_error":agreement,
          "candidate_backward_error":candidate["relative_backward_error"],
          "cuda_reference_passed":qualified,"scope":"single_manufactured_float64_system",
          "general_gpu_qualification":False,"speedup_measured":False,"remote_compute_started":False}
    return data|{"report_sha256":digest(data)}

def npu_probe(*,allow_probe=False):
    if allow_probe is not True:raise ValueError("Explicit accelerator runtime probe authorization required")
    try:
        import onnxruntime as ort
        providers=sorted(set(ort.get_available_providers()))
    except (ImportError,OSError,RuntimeError):
        providers=[]
    # These runtimes can expose more than one device class; presence is not NPU detection.
    candidates=[p for p in providers if p in ("QNNExecutionProvider","VitisAIExecutionProvider","OpenVINOExecutionProvider","CoreMLExecutionProvider")]
    data={"runtime_providers":providers,"potential_accelerator_providers":candidates,
          "npu_hardware_confirmed":False,"npu_inference_executed":False,"npu_enabled":False,
          "status":"runtime_candidates_only" if candidates else "no_candidate_runtime",
          "model_downloaded":False}
    return data|{"report_sha256":digest(data)}
