"""Bounded error replay from canonical training IDs only, paired retention gate."""
from collections import defaultdict
from fractions import Fraction
from .sapiens_unified import build,grade_one
from .sapiens_expanded import generate,grade
from .science import digest

def prepare(outputs,limit=128):
    if type(limit) is not int or not 1<=limit<=256 or not isinstance(outputs,list) or not 1<=len(outputs)<=4416:
        raise ValueError("Invalid replay budget")
    original,keys,_=build();expanded=generate()
    train={r["id"]:(r,"original") for r in original["train"]}
    train.update({r["id"]:(r,"expanded") for r in expanded["train"]})
    errors=defaultdict(list);correct=defaultdict(list);seen=set()
    for item in outputs:
        if not isinstance(item,dict) or set(item)!={"id","output"} or not isinstance(item["id"],str) or item["id"] not in train or item["id"] in seen or not isinstance(item["output"],str) or len(item["output"])>8192:
            raise ValueError("Only unique canonical training outputs accepted")
        ident=item["id"];seen.add(ident);row,source=train[ident]
        passed=grade_one(row,keys[ident],item["output"]) if source=="original" else grade(row,item["output"])
        group=(row["source"],row["family"],row["language"])
        (correct if passed else errors)[group].append(row)
    def balanced(groups,count):
        queues={k:sorted(v,key=lambda r:r["id"],reverse=True) for k,v in groups.items()}
        selected=[]
        while len(selected)<count and any(queues.values()):
            for k in sorted(queues):
                if queues[k]:selected.append(queues[k].pop())
                if len(selected)>=count:break
        return selected
    # Preserve previously successful training examples where available.
    retained=balanced(correct,limit//2)
    repairs=balanced(errors,limit-len(retained))
    retained=balanced(correct,limit-len(repairs))
    rows=[{k:r[k] for k in ("id","source","domain","family","language","prompt","completion")} | {"purpose":purpose}
          for purpose,items in (("retention",retained),("repair",repairs)) for r in items]
    data={"rows":rows,"diagnosed_examples":len(seen),"repair_examples":len(repairs),"retention_examples":len(retained),
          "training_outputs_sha256":digest(outputs),"replay_sha256":digest(rows),"holdout_used_for_training":False,
          "training_performed":False,"automatic_promotion":False}
    return data|{"report_sha256":digest(data)}

def retention(before,after):
    # Paired, complete canonical validation and transfer evaluations, not self-reported scores.
    original,keys,_=build();expanded=generate()
    groups={};gained=lost=0;passed=True
    if not isinstance(before,dict) or not isinstance(after,dict) or set(before)!={"validation","transfer"} or set(after)!=set(before):
        raise ValueError("Both held-out splits required")
    for split in ("validation","transfer"):
        rows=[(r,"original") for r in original[split]]+[(r,"expanded") for r in expanded[split]]
        ids={r["id"] for r,_ in rows}
        for phase in (before,after):
            if not isinstance(phase[split],dict) or set(phase[split])!=ids or any(not isinstance(v,str) or len(v)>8192 for v in phase[split].values()):
                raise ValueError("Complete paired canonical held-out outputs required")
        per=defaultdict(lambda:{"total":0,"before":0,"after":0,"gained":0,"lost":0})
        for r,source in rows:
            ident=r["id"]
            def check(value):return grade_one(r,keys[ident],value) if source=="original" else grade(r,value)
            b,a=check(before[split][ident]),check(after[split][ident])
            g=per[r["source"]];g["total"]+=1;g["before"]+=int(b);g["after"]+=int(a);g["gained"]+=int(a and not b);g["lost"]+=int(b and not a)
        for g in per.values():
            g["passed"]=g["lost"]==0 and Fraction(g["after"],g["total"])>=Fraction(4,5)
            passed=passed and g["passed"];gained+=g["gained"];lost+=g["lost"]
        groups[split]=dict(per)
    data={"groups":groups,"gained":gained,"lost":lost,"internal_gate_passed":passed and gained>0,
          "before_sha256":digest(before),"after_sha256":digest(after),"independent_benchmark":False,
          "automatic_promotion":False,"expert_quality_certified":False}
    return data|{"report_sha256":digest(data)}
