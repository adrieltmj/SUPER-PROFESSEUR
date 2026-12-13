"""Scaffolded multi-model proposals, separately scored from autonomous planning."""
from .sapiens_semantic import expected_plan,fingerprint
from .sapiens_compact import propose_compact
from .sapiens import ReasoningError,Step,execute_plan,resolve_inputs
from .providers import ProviderError

async def staged_plan(providers,goal):
    if not 1<=len(providers)<=2:raise ReasoningError("One or two providers required")
    try:target=expected_plan(goal)
    except ReasoningError:target=None
    if target is None:return {"status":"unsupported_goal","model_calls":0,"steps":[],"verified":False,"executed":False}
    # The deterministic decomposition supplies individual tasks. This is assistance,
    # not autonomous semantic understanding. Pure arithmetic is used internally
    # to prepare later prompts; no external effects or user plan execution.
    results={};trials=[];calls=0;selected=[]
    for step in target.steps:
        inputs=resolve_inputs(step.inputs,step.dependencies,results)
        op=inputs["operation"];left,right=inputs["a"],inputs["b"]
        task={"add":f"add {left} and {right}","subtract":f"subtract {right} from {left}","multiply":f"multiply {left} by {right}","divide":f"divide {left} by {right}"}[op]
        matched=False
        for index,provider in enumerate(providers):
            calls+=1
            try:
                p=await propose_compact(provider,task)
                ok=False
                if p["status"]=="unverified_model_plan":
                    candidate=p["steps"][0]["inputs"]
                    expected=Step("s1","arithmetic",inputs)
                    proposed=Step("s1","arithmetic",candidate)
                    ok=fingerprint([expected])==fingerprint([proposed])
                trials.append({"step":step.id,"provider_index":index,"provider":p.get("provider"),"status":"matched" if ok else "rejected"})
                if ok:matched=True;break
            except (ProviderError,ReasoningError):trials.append({"step":step.id,"provider_index":index,"status":"provider_or_validation_error"})
        if not matched:return {"status":"no_matching_proposal","model_calls":calls,"trials":trials,"steps":[],"verified":False,"executed":False,"scaffolded":True}
        r=execute_plan([Step("s1","arithmetic",inputs)],None)
        if r["status"]!="completed":return {"status":"invalid_calculation","model_calls":calls,"trials":trials,"steps":[],"verified":False,"executed":False,"scaffolded":True}
        results[step.id]=r["steps"][0]["output"]
        selected.append({"id":step.id,"tool":step.tool,"inputs":step.inputs,"dependencies":list(step.dependencies)})
    return {"status":"matched_scaffolded_plan","model_calls":calls,"trials":trials,"steps":selected,"verified":False,"executed":False,
            "scaffolded":True,"internal_pure_calculation":True,"autonomous_planning":False,"requires_explicit_execution":True}
