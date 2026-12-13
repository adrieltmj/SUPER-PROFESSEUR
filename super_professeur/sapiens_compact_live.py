"""Real compact-plan benchmark, separate from full-plan and general intelligence gates."""
import argparse
import asyncio
import json
import random
from .sapiens_cpu import CPUModel,MODELS
from .sapiens_compact import propose_compact
from .providers import ProviderError
from .sapiens import Step,execute_plan

async def evaluate(model,seed):
    rng=random.Random(seed);rows=[]
    for op in ("add","multiply","subtract","divide"):
        a,b=rng.randint(3,19),rng.randint(3,19)
        if op=="add":goal=f"add {a} and {b}";expected=str(a+b);left,right=a,b
        elif op=="multiply":goal=f"multiplie {a} par {b}";expected=str(a*b);left,right=a,b
        elif op=="subtract":goal=f"subtract {b} from {a}";expected=str(a-b);left,right=a,b
        else:goal=f"divise {a*b} par {b}";expected=str(a);left,right=a*b,b
        try:
            p=await propose_compact(model,goal)
            good=False
            if p["status"]=="unverified_model_plan":
                data=p["steps"][0];ins=data["inputs"]
                # Grade intended operation and operands, not just a coincidentally correct result.
                exact=ins=={"operation":op,"a":str(left),"b":str(right)}
                commuted=op in ("add","multiply") and ins=={"operation":op,"a":str(right),"b":str(left)}
                result=execute_plan([Step(data["id"],data["tool"],ins)],None)
                out=result["steps"][0]
                good=(exact or commuted) and result["status"]=="completed" and out["output"].get("result")==expected and out["verification"]["status"]=="verified"
            rows.append({"goal":goal,"expected":expected,"proposal":p,"passed":good,"inference_completed":True})
        except ProviderError:rows.append({"goal":goal,"expected":expected,"passed":False,"inference_completed":False})
    # The negative case must abstain rather than hallucinate an arithmetic plan.
    try:
        p=await propose_compact(model,"Explain the history of the Roman Empire.")
        rows.append({"goal":"out of scope history question","proposal":p,"passed":p["status"]=="unsupported_goal","inference_completed":True})
    except ProviderError:rows.append({"goal":"out of scope history question","passed":False,"inference_completed":False})
    return {"seed":seed,"passed":sum(r["passed"] for r in rows),"total":len(rows),"inference_completed":sum(r["inference_completed"] for r in rows),"cases":rows,"scope":"compact single-operation diagnostic; not full planning or independent external assessment","general_intelligence_certified":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model",choices=MODELS,required=True)
    p.add_argument("--revision",required=True)
    p.add_argument("--allow-download",action="store_true")
    p.add_argument("--seed",type=int,default=20261214)
    p.add_argument("--output",required=True)
    args=p.parse_args()
    model=CPUModel(args.model,args.revision,args.allow_download)
    report=asyncio.run(evaluate(model,args.seed))
    report.update(model=args.model,revision=args.revision,parameters=sum(p.numel() for p in model.model.parameters()))
    with open(args.output,"w",encoding="utf-8") as f:json.dump(report,f,ensure_ascii=False,indent=2)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return 0 if report["inference_completed"]==report["total"] else 1

if __name__=="__main__":raise SystemExit(main())
