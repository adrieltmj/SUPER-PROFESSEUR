"""Conservative local thermal policy and reproducible CPU timing."""
import time
import math
from pathlib import Path
from .titan_compute import hardware,execute
from .titan_autotune import recommend
from .science import digest

def temperatures(root="/sys/class/thermal"):
    # Only local OS-reported CPU/package/SoC-labelled sensors.
    rows=[]
    for p in sorted(Path(root).glob("thermal_zone*"))[:64]:
        try:
            kind=(p/"type").read_text(encoding="ascii").strip()[:80]
            if not any(s in kind.casefold() for s in ("cpu","pkg","package","soc")):continue
            raw=(p/"temp").read_text(encoding="ascii").strip()
            value=int(raw)/1000
            if -20<=value<=150:rows.append({"sensor":p.name,"type":kind,"temperature_c":value})
        except (OSError,UnicodeError,ValueError):continue
    return rows

def policy(info,sensors,mode="balanced"):
    if mode not in ("eco","balanced","performance") or not isinstance(sensors,list) or len(sensors)>64:raise ValueError("Invalid thermal policy")
    values=[]
    for s in sensors:
        if not isinstance(s,dict):raise ValueError("Invalid temperature sensor")
        v=s.get("temperature_c")
        if type(v) not in (int,float) or not math.isfinite(v) or not -20<=v<=150:raise ValueError("Invalid temperature")
        values.append(v)
    peak=max(values) if values else None
    effective="eco" if peak is None or peak>=75 else mode
    p=recommend(info,effective)
    pause=peak is not None and peak>=85
    data={"requested_mode":mode,"effective_mode":effective,"peak_cpu_temperature_c":peak,
          "sensor_count":len(values),"pause_new_batches":pause,"cpu_workers":0 if pause else p["cpu_workers"],
          "reason":"hot" if pause else "temperature_unknown" if peak is None else "warm" if peak>=75 else "normal",
          "thresholds_policy_only":True,"device_safety_certified":False,"energy_measured":False,
          "existing_jobs_automatically_stopped":False}
    return data|{"report_sha256":digest(data)}

def qualification(*,allow_compute=False,iterations=8,probe=hardware,sensor_probe=temperatures):
    if allow_compute is not True:raise ValueError("Explicit local benchmark authorization required")
    if type(iterations) is not int or not 1<=iterations<=32:raise ValueError("Invalid repeat count")
    info=probe();before=policy(info,sensor_probe(),"eco")
    if before["pause_new_batches"]:return {"status":"thermal_pause","before":before}
    if not before["cpu_workers"]:return {"status":"resource_budget_unavailable","before":before}
    task={"tool":"linear-system","inputs":{"matrix":[["4","-1"],["-1","4"]],"vector":["3","3"]}}
    wall=time.perf_counter();cpu=time.process_time();done=0;correct=0;stop=None
    for _ in range(iterations):
        current=policy(probe(),sensor_probe(),"eco")
        if current["pause_new_batches"]:stop="thermal_pause";break
        if not current["cpu_workers"]:stop="resource_budget_unavailable";break
        r=execute(task);done+=1
        correct+=int(r["status"]=="success" and r["result"]["particular_solution"]==["1","1"])
    elapsed=time.perf_counter()-wall;used=time.process_time()-cpu
    data={"status":"completed" if done==iterations else stop,"iterations":done,"correct":correct,
          "elapsed_seconds":elapsed,"process_cpu_seconds":used,"before":before,
          "after":policy(probe(),sensor_probe(),"eco"),"energy_joules":None,
          "energy_measured":False,"scope":"single_small_local_cpu_reference",
          "general_device_qualification":False,"gpu_npu_qualified":False}
    return data|{"report_sha256":digest(data)}
