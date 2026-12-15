"""Bounded train-only replay and paired retention decision for expanded learning."""
from collections import Counter
from .science import digest
from .sapiens_unified import build,grade_one
from .sapiens_expanded import generate,grade

def plan(old_outputs,new_outputs):
    old,original,old_manifest=build()
    new=generate()
    result=[];stats={}
    for name,rows,outputs,grader in (
        ("original",old["train"],old_outputs,lambda r,o:grade_one(r,original[r["id"]],o)),
        ("expanded",new["train"],new_outputs,grade)):
        if not isinstance(outputs,list) or len(outputs)!=len(rows):raise ValueError("Complete training diagnostics required")
        found={}
        for o in outputs:
            if not isinstance(o,dict) or set(o)!={"id","output"} or not isinstance(o["id"],str) or o["id"] in found or not isinstance(o["output"],str) or len(o["output"])>8192:
                raise ValueError("Invalid output")
            found[o["id"]]=o["output"]
        if set(found)!={r["id"] for r in rows}:raise ValueError("Unexpected training IDs")
        failed=[]
        for r in rows:
            item={k:r[k] for k in ("id","source","domain","family","language","prompt","completion")}
            result.append(item|{"copy":0})
            if not grader(r,found[r["id"]]):failed.append(item|{"copy":1})
        result.extend(failed);stats[name]={"base":len(rows),"repeated":len(failed)}
    return result,{"stats":stats,"examples":len(result),"replay_sha256":digest(result),
                   "holdout_used_for_training":False,"training_performed":False}

def retention(before,after):
    # Accept case-level booleans only, not unpaired totals; caller must grade raw outputs first.
    if not isinstance(before,dict) or not isinstance(after,dict) or not before or before.keys()!=after.keys():
        raise ValueError("Unpaired evaluations")
    groups={};passed=True
    for name,b in before.items():
        a=after[name]
        if not isinstance(b,dict) or not isinstance(a,dict) or not b or b.keys()!=a.keys() or any(type(x) is not bool for x in list(b.values())+list(a.values())):
            raise ValueError("Invalid paired cases")
        lost=sum(b[k] and not a[k] for k in b)
        n=sum(a.values());ok=lost==0 and 4*n>=3*len(a)
        groups[name]={"before":sum(b.values()),"after":n,"total":len(a),"lost":lost,"passed":ok}
        passed=passed and ok
    return {"groups":groups,"internal_gate_passed":passed,"independent_execution_verified":False,"automatic_promotion":False}
