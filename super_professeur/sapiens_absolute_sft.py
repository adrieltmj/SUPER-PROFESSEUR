"""Versioned supervised training plan and complete paired gate."""
import argparse
from collections import defaultdict
from fractions import Fraction
import json
from pathlib import Path
from .science import digest
from .math_tools import rational
from .sapiens_absolute_admission import corpus,review_status
from .sapiens_multitask_gpu import read_json
from .sapiens_unified import build,grade_one
from .sapiens_expanded import grade as expanded_grade
from .sapiens_absolute_corpus import grade as methods_grade

VERSION="absolute-sft-v1"
def curriculum():
    rows,m=corpus()
    train=rows["train"]
    heldout={s:rows[s] for s in ("validation","transfer")}
    ids=[r["id"] for r in train]
    eval_ids=[r["id"] for items in heldout.values() for r in items]
    if len(set(ids+eval_ids))!=len(ids)+len(eval_ids):raise ValueError("Split collision")
    data={"version":VERSION,"corpus_sha256":m["corpus_sha256"],"training_ids":ids,"evaluation_ids":eval_ids,
          "stage_counts":{"mixed_supervised":len(train)},"evaluation_counts":{s:len(v) for s,v in heldout.items()},
          "independent_benchmark":False,"pedagogical_preference_training":False}
    return rows,[("mixed_supervised",train)],heldout,data|{"plan_sha256":digest(data)}

def require_reviews(manifest,declarations):
    reviews=review_status(manifest,declarations)
    if any(r["status"]!="declared_approved" for r in reviews.values()):raise ValueError("Exact corpus versions require rights and scientific review declarations")
    return reviews

def paired(heldout,before,after):
    _,_,expected,_=curriculum()
    if heldout!=expected or set(before)!=set(expected) or set(after)!=set(expected):raise ValueError("Complete canonical held-out cohort required")
    _,keys,_=build()
    result={};gain=lost=0
    for split,items in expected.items():
        ids={r["id"] for r in items}
        for phase in (before,after):
            if not isinstance(phase[split],dict) or set(phase[split])!=ids or any(not isinstance(x,str) or len(x)>8192 for x in phase[split].values()):raise ValueError("Invalid paired outputs")
        groups=defaultdict(lambda:{"total":0,"before":0,"after":0,"gained":0,"lost":0})
        for r in items:
            def correct(text):
                if r["source"]=="absolute_methods":return methods_grade(r,text)
                if r["source"]=="expanded":return expanded_grade(r,text)
                return grade_one(r,keys[r["id"]],text)
            b,c=correct(before[split][r["id"]]),correct(after[split][r["id"]])
            g=groups[(r["source"],r["language"])]
            g["total"]+=1;g["before"]+=int(b);g["after"]+=int(c)
            g["gained"]+=int(c and not b);g["lost"]+=int(b and not c)
        per=[]
        for (source,language),g in sorted(groups.items()):
            g["passed"]=g["lost"]==0 and 5*g["after"]>=4*g["total"]
            gain+=g["gained"];lost+=g["lost"]
            per.append({"source":source,"language":language}|g)
        result[split]={"groups":per,"total":len(items),"passed":all(g["passed"] for g in per)}
    data={"splits":result,"gained":gain,"lost":lost,"internal_gate_passed":gain>0 and all(v["passed"] for v in result.values()),
          "before_sha256":digest(before),"after_sha256":digest(after),"independent_benchmark":False,"automatic_promotion":False}
    return data|{"report_sha256":digest(data)}

def budget(hourly_rate,maximum_cost,seconds_per_update,seconds_per_generation,setup_minutes="15"):
    rate,cap,step,gen,setup=map(rational,(hourly_rate,maximum_cost,seconds_per_update,seconds_per_generation,setup_minutes))
    if min(rate,cap,step,gen)<=0 or setup<0 or max(rate,cap,step,gen,setup)>100000:raise ValueError("Invalid budget assumptions")
    _,stages,heldout,plan=curriculum()
    updates=(2*len(stages[0][1])+3)//4
    generations=2*(sum(map(len,heldout.values()))+6)
    seconds=updates*step+generations*gen+setup*60
    cost=seconds*rate/3600*Fraction(5,4)
    return {"schema":VERSION,"plan_sha256":plan["plan_sha256"],"optimizer_updates":updates,
            "generation_cases":generations,"estimated_seconds":str(seconds),"buffered_compute_usd":str(cost),
            "within_declared_cap":cost<=cap,"provider_budget_enforced":False,"storage_network_tax_included":False,
            "operator_supplied_timings":True,"training_started":False}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("action",choices=("plan","train"))
    for key in ("hourly-rate","maximum-cost","seconds-per-update","seconds-per-generation"):p.add_argument("--"+key,required=True)
    p.add_argument("--setup-minutes",default="15");p.add_argument("--reviews",type=Path);p.add_argument("--output",type=Path)
    p.add_argument("--max-minutes",type=int);p.add_argument("--allow-compute",action="store_true");p.add_argument("--allow-download",action="store_true")
    a=p.parse_args()
    inputs=(a.hourly_rate,a.maximum_cost,a.seconds_per_update,a.seconds_per_generation,a.setup_minutes)
    result=budget(*inputs)
    if a.action=="train":
        if not a.output or not a.reviews or not a.allow_compute or not result["within_declared_cap"] or a.max_minutes is None or not 1<=a.max_minutes<=1440:p.error("Explicit compute, reviews, estimated budget and runtime cap required")
        from .sapiens_staged_training import run
        result=run(a.output,"cuda",allow_compute=True,allow_download=a.allow_download,preset="absolute",max_minutes=a.max_minutes,reviews=read_json(a.reviews,16384),budget_inputs=inputs)
    print(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))
if __name__=="__main__":main()
