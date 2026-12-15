"""Bounded, read-only coordination of existing engines. No autonomous execution."""
import re
from .science import canonical,digest
from .math_tools import arithmetic
from .sapiens_proofs import checked_entailment
from .genesis_discovery import explore
from .genesis_simulation import simulate
from .cosmos_compute import system,minimize_quadratic,uncertainty
from .titan_compute import hardware,choose_workers
from .cosmos_calculus import calculus,interpolate
from .cosmos_chemistry import composition
from .cosmos_design import solid
from .cosmos_laboratory import resistor_network
from .genesis_hypotheses import relation
from .genesis_engineering import insulation

VERSION="omega-plan-v1"
TOOLS={
    "arithmetic":("SAPIENS",arithmetic),
    "calculus":("COSMOS",calculus),
    "interpolation":("COSMOS",interpolate),
    "composition":("COSMOS",composition),
    "solid":("COSMOS",solid),
    "resistor-network":("COSMOS",resistor_network),
    "relation":("GENESIS",relation),
    "insulation":("GENESIS",insulation),
    "logic":("SAPIENS",checked_entailment),
    "explore":("GENESIS",explore),
    "simulate":("GENESIS",simulate),
    "linear-system":("COSMOS",system),
    "quadratic-box":("COSMOS",minimize_quadratic),
    "uncertainty":("COSMOS",uncertainty),
}
PRIVATE={"literature":("PROMETHEUS",{"query","limit"}),
         "review":("VERITAS",{"ident"}),
         "learning-profile":("ATHENA",set()),
         "resources":("TITAN",set())}

def resolve(value,prior,depth=0):
    if depth>10:raise ValueError("Input nesting exceeds bounds")
    if isinstance(value,dict):
        if "$ref" in value:
            if set(value)!={"$ref"} or not isinstance(value["$ref"],str):
                raise ValueError("Invalid reference")
            parts=value["$ref"].split(".")
            if len(parts)<2 or len(parts)>6 or parts[0] not in prior:
                raise ValueError("Reference requires an earlier successful step")
            item=prior[parts[0]]
            # Only scalar numeric values from computational tools can flow across steps.
            if item["engine"] not in ("SAPIENS","GENESIS","COSMOS"):
                raise ValueError("Private evidence cannot be referenced as a computation input")
            result=item["result"]
            for key in parts[1:]:
                if isinstance(result,dict) and key in result:result=result[key]
                elif isinstance(result,list) and key.isdecimal() and len(key)<=3 and int(key)<len(result):
                    result=result[int(key)]
                else:raise ValueError("Unknown result path")
            if type(result) not in (str,int,float) or len(str(result))>64:
                raise ValueError("Reference requires a bounded scalar")
            return str(result)
        return {k:resolve(v,prior,depth+1) for k,v in value.items()}
    if isinstance(value,list):return [resolve(v,prior,depth+1) for v in value]
    return value

def execute(steps,*,owner,documents,review,athena):
    if not isinstance(steps,list) or not 1<=len(steps)<=4:
        raise ValueError("Plan requires 1–4 steps")
    if len(canonical(steps).encode())>12000:raise ValueError("Plan exceeds byte limit")
    names=set()
    for step in steps:
        if not isinstance(step,dict) or set(step)!={"id","tool","inputs"} or not isinstance(step["id"],str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,23}",step["id"]) or step["id"] in names:
            raise ValueError("Invalid or duplicate step ID")
        if not isinstance(step["tool"],str) or step["tool"] not in TOOLS.keys()|PRIVATE.keys() or not isinstance(step["inputs"],dict):
            raise ValueError("Unsupported tool or input")
        names.add(step["id"])
    prior={};trace=[]
    for step in steps:
        name,tool=step["id"],step["tool"]
        engine=(TOOLS[tool] if tool in TOOLS else PRIVATE[tool])[0]
        try:
            args=resolve(step["inputs"],prior)
            if tool in TOOLS:
                result=TOOLS[tool][1](**args)
            else:
                keys=PRIVATE[tool][1]
                if not set(args)<=keys:raise ValueError("Unsupported arguments")
                if tool=="literature":
                    result=documents.vector_search(owner,**args)
                elif tool=="review":
                    result=review.get(owner,**args)
                elif tool=="learning-profile":
                    result=athena.profile(owner)
                else:
                    info=hardware()
                    result={**info,"recommended_workers":choose_workers(info)}
            item={"id":name,"tool":tool,"engine":engine,"status":"completed","result":result}
            if len(canonical(item).encode())>256000:raise ValueError("Result exceeds limit")
        except (ValueError,TypeError,KeyError,IndexError,LookupError,RecursionError,OverflowError):
            trace.append({"id":name,"tool":tool,"engine":engine,"status":"failed","error":"Invalid inputs or unavailable result"})
            break
        trace.append(item);prior[name]=item
    report={"version":VERSION,"status":"completed" if len(prior)==len(steps) else "stopped",
            "trace":trace,"plan_sha256":digest(steps),"scientific_claim_verified":False,
            "automatic_tool_selection":False,"external_network_used":False,"training_performed":False}
    return {**report,"report_sha256":digest(report)}
