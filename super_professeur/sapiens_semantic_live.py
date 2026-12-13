"""Real guarded sequence-plan diagnostic with separate abstention and neural scores."""
import argparse
import asyncio
import json
import random
from .sapiens_cpu import CPUModel,MODELS
from .sapiens_semantic import guarded_proposal
from .sapiens import Step,execute_plan

async def evaluate(model,seed):
    rng=random.Random(seed)
    rows=[]
    for language in ("en","fr"):
        a,b,c=(rng.randint(3,19) for i in range(3))
        goal=f"add {a} and {b} then multiply the result by {c}" if language=="en" else f"additionne {a} et {b} puis multiplie le résultat par {c}"
        rows.append((goal,str((a+b)*c)))
        goal=f"multiply {a} by {b} then subtract {c} from the result" if language=="en" else f"multiplie {a} par {b} puis soustrais {c}"
        rows.append((goal,str(a*b-c)))
    records=[]
    for goal,expected in rows:
        report=await guarded_proposal([model],goal)
        passed=False
        if report["status"]=="matched_proposal":
            steps=[Step(s["id"],s["tool"],s["inputs"],tuple(s["dependencies"])) for s in report["steps"]]
            result=execute_plan(steps,None)
            passed=result["status"]=="completed" and result["steps"][-1]["output"].get("result")==expected and all(s["verification"]["status"]=="verified" for s in result["steps"])
        records.append({"goal":goal,"expected":expected,"passed":passed,"report":report})
    negative=[]
    for goal in ("Explain the history of Rome","add 2 and 3 then delete files"):
        r=await guarded_proposal([model],goal)
        negative.append({"goal":goal,"passed":r["status"]=="unsupported_goal" and r["model_calls"]==0,"report":r})
    return {"seed":seed,"neural_passed":sum(r["passed"] for r in records),"neural_total":len(records),
            "guard_passed":sum(r["passed"] for r in negative),"guard_total":len(negative),
            "neural_calls":sum(r["report"]["model_calls"] for r in records),
            "provider_errors":sum(t["status"]=="provider_unavailable" for r in records for t in r["report"].get("trials",[])),
            "neural_cases":records,"guard_cases":negative,
            "scope":"controlled bilingual arithmetic only; guard abstention is not neural abstention",
            "external_evaluation":False,"general_intelligence_certified":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model",choices=MODELS,required=True)
    p.add_argument("--revision",required=True)
    p.add_argument("--allow-download",action="store_true")
    p.add_argument("--seed",type=int,default=20261216)
    p.add_argument("--output",required=True)
    args=p.parse_args()
    model=CPUModel(args.model,args.revision,args.allow_download)
    report=asyncio.run(evaluate(model,args.seed))
    report.update(model=args.model,revision=args.revision)
    with open(args.output,"w",encoding="utf-8") as f:json.dump(report,f,ensure_ascii=False,indent=2)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return 0 if report["neural_calls"]==report["neural_total"] and report["provider_errors"]==0 and report["guard_passed"]==report["guard_total"] else 1

if __name__=="__main__":raise SystemExit(main())
