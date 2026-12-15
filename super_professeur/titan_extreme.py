"""Conservative dynamic admission and model-memory estimates. No automatic provisioning."""
from .titan_resources import detect
from .titan_autotune import recommend,ADMISSION,MIB
from .titan_thermal import policy,temperatures
from .titan_compute import hardware,validate_tasks,execute
from .science import digest

def seal(data):return data|{"report_sha256":digest(data)}

def adaptive(info,sensors,mode="balanced"):
    thermal=policy(info,sensors,mode)
    p=recommend(info,thermal["effective_mode"])
    allowed=not thermal["pause_new_batches"] and p["new_batch_allowed"]
    return seal({"thermal":thermal,"memory_policy":p,"new_work_allowed":allowed,
                 "cpu_workers":p["cpu_workers"] if allowed else 0,
                 "accelerator_policy":"explicit_qualification_required",
                 "automatic_gpu_enabled":False,"automatic_npu_enabled":False,
                 "remote_compute_started":False,"hard_os_quota_enforced":False})

def model_budget(parameters,weight_bits,layers,kv_heads,head_dim,context_tokens,batch_size,kv_bits,available_bytes,*,overhead_mib=512):
    fields=((parameters,1,200_000_000_000),(layers,1,256),(kv_heads,1,128),
            (head_dim,1,512),(context_tokens,1,131072),(batch_size,1,16),
            (available_bytes,0,2**50),(overhead_mib,256,32768))
    if any(type(v) is not int or not lo<=v<=hi for v,lo,hi in fields) or type(weight_bits) is not int or weight_bits not in (4,8,16,32) or type(kv_bits) is not int or kv_bits not in (8,16,32):
        raise ValueError("Invalid bounded model specification")
    weights=(parameters*weight_bits+7)//8
    kv=(2*layers*kv_heads*head_dim*context_tokens*batch_size*kv_bits+7)//8
    # 25% estimate allowance for quantization metadata, allocator and other buffers,
    # plus a declared fixed overhead. This does not establish an actual fit.
    estimate=(5*(weights+kv)+3)//4+overhead_mib*MIB
    budget=available_bytes//2
    return seal({"weight_bytes_lower_bound":weights,"kv_cache_bytes_estimate":kv,
                 "estimated_total_bytes":estimate,"recommended_budget_bytes":budget,
                 "within_estimated_budget":estimate<=budget,"shortfall_bytes":max(0,estimate-budget),
                 "weight_bits":weight_bits,"kv_bits":kv_bits,"context_tokens":context_tokens,
                 "batch_size":batch_size,"model_loaded":False,"actual_memory_fit_certified":False,
                 "training_memory_estimated":False,"scope":"decoder_inference_single_memory_pool_estimate"})

def guarded_batch(tasks,mode="eco",*,allow_compute=False,probe=hardware,sensor_probe=temperatures,admission=ADMISSION):
    if allow_compute is not True:raise ValueError("Explicit compute authorization required")
    validated=validate_tasks(tasks)
    if mode not in ("eco","balanced","performance") or len(validated)>{"eco":4,"balanced":8,"performance":16}[mode]:
        raise ValueError("Task count exceeds mode limit")
    results=[];reason=None
    for i,t in enumerate(validated):
        p=adaptive(probe(),sensor_probe(),mode)
        if not p["new_work_allowed"]:
            reason="thermal_pause" if p["thermal"]["pause_new_batches"] else "memory_budget_unavailable";break
        try:
            with admission.claim(p["memory_policy"],1):
                result=execute(t)
        except ValueError:
            reason="local_admission_denied";break
        results.append({"ordinal":i,"task_sha256":digest(t),**result})
        if result["status"]!="success":reason="task_failed";break
    return seal({"status":"completed" if reason is None else "stopped","stop_reason":reason,
                 "results":results,"remaining_tasks":len(validated)-len(results),
                 "network_used":False,"model_required":False,"serial_execution":True,
                 "resources_rechecked_between_tasks":True,"running_task_preempted":False,
                 "energy_measured":False,"hard_timeout_enforced":False})

def runtime(mode="balanced"):
    info=detect(probe_cuda=False)
    return {"hardware":info,"adaptive":adaptive(info,temperatures(),mode),"network_used":False}
