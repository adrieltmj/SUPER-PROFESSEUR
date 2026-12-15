"""Offline deterministic teaching and scientific calculation, no network client."""
from .titan_compute import execute,validate_tasks
from .titan_resources import profile
from .athena_tutor import tutor
from .science import digest

def calculate(tasks,info,mode="eco"):
    validated=validate_tasks(tasks)
    policy=profile(info,mode)
    if not policy["new_work_allowed"]:return {"status":"low_memory","results":[],"network_used":False}
    cap={"eco":4,"balanced":8,"performance":16}[mode]
    if len(validated)>cap:raise ValueError("Task count exceeds offline session policy")
    results=[]
    for i,t in enumerate(validated):
        value=execute(t)
        results.append({"ordinal":i,"task_sha256":digest(t),**value})
        if value["status"]!="success":break
    data={"status":"completed" if len(results)==len(validated) and all(r["status"]=="success" for r in results) else "stopped",
          "results":results,"network_used":False,"model_weights_required":False,
          "automatic_training":False,"energy_saving_measured":False}
    return data|{"report_sha256":digest(data)}

async def explain(goal,inputs,mode="hint"):
    result=await tutor(goal,inputs,mode,provider=None,allow_model=False)
    return {"lesson":result,"network_used":False,"neural_model_used":False,
            "scope":"deterministic_offline_tutoring"}
