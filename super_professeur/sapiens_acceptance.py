"""Live diagnostic with generated tasks, objective grading and explicit limitations."""
import argparse
import asyncio
import json
import random
import time
from .contracts import ModelRequest
from .providers import ModelRouter,ProviderError
from .sapiens_cpu import CPUModel,MODELS
from .sapiens_planner import propose_plan,parse_plan
from .sapiens import execute_plan
from .sapiens_grading import grade_task

def tasks(seed):
    rng=random.Random(seed)
    a,b,c,d=[rng.randint(3,19) for _ in range(4)]
    return (
      ("arithmetic","Answer only the integer: "+str(a)+" + "+str(b),str(a+b)),
      ("arithmetic","Answer only the integer: "+str(c)+" * "+str(d),str(c*d)),
      ("logic","Answer only YES or NO. P implies Q. P is true. Must Q be true?","yes"),
      ("logic","Answer only YES or NO. P implies Q. Q is true. Must P be true?","no"),
      ("context","Remember the exact word: cobalt. Answer only with that word.","cobalt"),
      ("physics",f"Answer only the integer in meters: travel at {a} m/s for {c} seconds.",str(a*c)),
    )

async def assess(model,knowledge,seed):
    rows=[]
    for group,prompt,expected in tasks(seed):
        start=time.monotonic()
        try:
            r=await model.generate(ModelRequest(prompt,24))
            actual=r.text.strip().casefold()
            grades=grade_task(prompt,actual,expected)
            rows.append({"category":group,"passed":grades["strict"],"normalized_passed":grades["normalized"],"actual":actual[:256],"expected":expected,"seconds":round(time.monotonic()-start,3),"inference_completed":True})
        except ProviderError:
            rows.append({"category":group,"passed":False,"inference_completed":False,"error":"provider_error"})
    plans=[]
    rng=random.Random(seed+1)
    for op in ("add","multiply"):
        a,b=rng.randint(3,19),rng.randint(3,19)
        goal=f"{op} {a} and {b} using one arithmetic step"
        expected=str(a+b if op=="add" else a*b)
        try:
            proposal=await propose_plan(model,goal)
            if proposal["status"]=="unverified_model_plan":
                steps=parse_plan(json.dumps({"steps":proposal["steps"]}))
                # Execute only the pre-authorized pure tools in this diagnostic; never in production automatically.
                result=execute_plan(steps,knowledge)
                outputs=[s["output"] for s in result["steps"]]
                passed=result["status"]=="completed" and len(steps)==1 and steps[0].tool=="arithmetic" and outputs[0].get("result")==expected
            else:
                passed=False
            plans.append({"goal":goal,"expected":expected,"status":proposal["status"],"passed":passed})
        except ProviderError:
            plans.append({"goal":goal,"expected":expected,"status":"provider_error","passed":False})
    return {"seed":seed,"answers":rows,"plans":plans,"answers_passed":sum(x["passed"] for x in rows),"answers_total":len(rows),
            "normalized_answers_passed":sum(x.get("normalized_passed",False) for x in rows),"plans_passed":sum(x["passed"] for x in plans),"plans_total":len(plans),
            "inference_completed":sum(x["inference_completed"] for x in rows),
            "scope":"generated internal diagnostic, not independently held-out",
            "general_intelligence_certified":False}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model",choices=MODELS,required=True)
    parser.add_argument("--seed",type=int,default=20261212)
    parser.add_argument("--output",required=True)
    parser.add_argument("--allow-download",action="store_true")
    parser.add_argument("--revision")
    args=parser.parse_args()
    if not args.revision and not args.allow_download:
        parser.error("Provide a cached immutable revision or allow download explicitly")
    revision=args.revision
    if revision is None:
        from huggingface_hub import HfApi
        revision=HfApi().model_info(args.model,timeout=30).sha
    from .config import Settings
    from .storage import Store
    from .knowledge import Knowledge
    store=Store(Settings.from_env().database);store.initialize()
    k=Knowledge(store);k.initialize()
    model=CPUModel(args.model,revision,args.allow_download)
    report=asyncio.run(assess(model,k,args.seed))
    report.update(model=args.model,revision=revision,parameters=sum(p.numel() for p in model.model.parameters()))
    with open(args.output,"w",encoding="utf-8") as f:
        json.dump(report,f,ensure_ascii=False,indent=2)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    # CI must prove actual inference. Quality is a separate gate and never silently counted as passed.
    return 0 if report["inference_completed"]==report["answers_total"] else 1

if __name__=="__main__":
    raise SystemExit(main())
