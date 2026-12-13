"""Pinned real CPU routing diagnostic. Scaffolding and autonomous scores stay distinct."""
import argparse
import asyncio
import json
from .sapiens_cpu import CPUModel
from .sapiens_staged import staged_plan
from .sapiens import Step,execute_plan

MODELS=(("Qwen/Qwen2.5-1.5B-Instruct","989aa7980e4cf806f80c7fef2b1adb7bc71aa306"),
        ("HuggingFaceTB/SmolLM2-360M-Instruct","a10cc1512eabd3dde888204e902eca88bddb4951"))

CASES=(("multiply 7 by 8 then subtract 11 from the result","45"),
       ("multiplie 13 par 6 puis soustrais 9","69"),
       ("add 9 and 12 then divide the result by 7","3"))

async def evaluate(providers):
    cases=[]
    for question,expected in CASES:
        p=await staged_plan(providers,question)
        passed=False
        if p["status"]=="matched_scaffolded_plan":
            steps=[Step(s["id"],s["tool"],s["inputs"],tuple(s["dependencies"])) for s in p["steps"]]
            r=execute_plan(steps,None)
            passed=r["status"]=="completed" and r["steps"][-1]["output"].get("result")==expected and all(s["verification"]["status"]=="verified" for s in r["steps"])
        cases.append({"question":question,"expected":expected,"passed":passed,"report":p})
    rejected=await staged_plan(providers,"Explain a new theory of gravity")
    return {"passed":sum(c["passed"] for c in cases),"total":len(cases),"cases":cases,
            "model_calls":sum(c["report"]["model_calls"] for c in cases),
            "fallback_attempts":sum(t.get("provider_index",0)>0 for c in cases for t in c["report"].get("trials",[])),
            "provider_errors":sum(t["status"]=="provider_or_validation_error" for c in cases for t in c["report"].get("trials",[])),
            "guard_passed":rejected["status"]=="unsupported_goal" and rejected["model_calls"]==0,
            "scope":"assisted arithmetic, not autonomous decomposition or external evaluation","autonomous_planning":False}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-download",action="store_true")
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    providers=[CPUModel(name,revision,args.allow_download) for name,revision in MODELS]
    report=asyncio.run(evaluate(providers))
    report["checkpoints"]=[{"name":name,"revision":revision} for name,revision in MODELS]
    with open(args.output,"w",encoding="utf-8") as f:json.dump(report,f,ensure_ascii=False,indent=2)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    # Quality, provider availability, and guard are separately reported.
    return 0 if report["model_calls"]>0 and report["guard_passed"] and report["provider_errors"]==0 else 1

if __name__=="__main__":raise SystemExit(main())
