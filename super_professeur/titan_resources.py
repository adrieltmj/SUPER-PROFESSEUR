"""Conservative startup resource recommendations, not hardware certification."""
import platform
from .titan_compute import hardware
from .science import digest

MIB=1024**2
GIB=1024**3
MODES=("eco","balanced","performance")

def profile(info,mode="balanced",*,allow_accelerator=False):
    if mode not in MODES or not isinstance(info,dict) or type(info.get("cpu_budget")) is not int or info["cpu_budget"]<1:
        raise ValueError("Invalid resource profile")
    ram=info.get("available_ram_bytes")
    if ram is not None and (type(ram) is not int or ram<0):raise ValueError("Invalid RAM measurement")
    gpu=info.get("gpu_free_bytes")
    if gpu is not None and (type(gpu) is not int or gpu<0):raise ValueError("Invalid VRAM measurement")
    # Leave at least half of measured available RAM unallocated by this recommendation.
    cap={"eco":1,"balanced":2,"performance":4}[mode]
    budget=None if ram is None else ram//2
    workers=min(info["cpu_budget"],cap,1 if budget is None else budget//(512*MIB))
    neural_budget=0 if budget is None else min(budget,{"eco":GIB,"balanced":4*GIB,"performance":8*GIB}[mode])
    cuda=allow_accelerator is True and info.get("cuda_available") is True and gpu is not None and gpu>=2*GIB and mode!="eco"
    data={"mode":mode,"workers":max(0,workers),"cpu_threads_per_worker":1,
          "available_ram_bytes":ram,"recommended_working_set_bytes":budget,
          "local_model_weight_budget_bytes":neural_budget,
          "preferred_compute":"cuda_candidate" if cuda else "cpu",
          "gpu_free_bytes":gpu,"npu_status":"unqualified","npu_enabled":False,
          "new_work_allowed":workers>0,"energy_policy":"minimize_parallelism" if mode=="eco" else "bounded_parallelism",
          "resource_limits_enforced_by_os":False,"energy_saving_measured":False,
          "model_memory_fit_certified":False}
    return data|{"profile_sha256":digest(data)}

def detect(*,probe_cuda=False):
    info=hardware()
    info.update({"platform":platform.system(),"architecture":platform.machine(),
                 "cuda_available":False,"gpu_free_bytes":None,"gpu_probe_performed":False})
    if probe_cuda is True:
        try:
            import torch
            info["gpu_probe_performed"]=True
            if torch.cuda.is_available():
                info["cuda_available"]=True
                info["gpu_free_bytes"]=int(torch.cuda.mem_get_info(0)[0])
        except (ImportError,OSError,RuntimeError):
            info["cuda_available"]=False
            info["gpu_free_bytes"]=None
    return info

def startup(mode="balanced",*,allow_accelerator=False):
    info=detect(probe_cuda=allow_accelerator is True and mode!="eco")
    from .titan_autotune import recommend
    return {"hardware":info,"recommendation":profile(info,mode,allow_accelerator=allow_accelerator),
            "adaptive_batch_policy":recommend(info,mode),
            "automatic_model_download":False,"remote_compute_started":False}
