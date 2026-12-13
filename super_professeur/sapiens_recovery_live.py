"""Controlled primary failure with a real pinned fallback. Not spontaneous failure evidence."""
import argparse
import asyncio
import json
from .contracts import ModelResponse
from .providers import ProviderError
from .sapiens_cpu import CPUModel
from .sapiens_staged import staged_plan
from .sapiens import Step,execute_plan

CHECKPOINT="Qwen/Qwen2.5-1.5B-Instruct"
REVISION="989aa7980e4cf806f80c7fef2b1adb7bc71aa306"

class OfflinePrimary:
    async def generate(self,request):
        raise ProviderError("controlled_test_outage")

class WrongPrimary:
    async def generate(self,request):
        return ModelResponse('{"op":"add","a":"1","b":"1"}',"controlled_wrong_primary")

async def evaluate(fallback):
    rows=[]
    for label,primary,goal,expected in (
        ("outage",OfflinePrimary(),"add 7 and 9 then multiply the result by 3","48"),
        ("wrong_proposal",WrongPrimary(),"multiply 6 by 8 then subtract 7 from the result","41"),
    ):
        report=await staged_plan([primary,fallback],goal)
        attempts=sum(t.get("provider_index")==1 for t in report.get("trials",[]))
        passed=False
        if report["status"]=="matched_scaffolded_plan":
            steps=[Step(s["id"],s["tool"],s["inputs"],tuple(s["dependencies"])) for s in report["steps"]]
            r=execute_plan(steps,None)
            passed=attempts==len(steps) and r["status"]=="completed" and r["steps"][-1]["output"].get("result")==expected and all(s["verification"]["status"]=="verified" for s in r["steps"])
        rows.append({"scenario":label,"passed":passed,"fallback_attempts":attempts,"report":report})
    return {"passed":sum(r["passed"] for r in rows),"total":len(rows),"cases":rows,
            "controlled_primary_failures":True,"autonomous_planning":False,
            "scope":"injected primary failure, actual fallback model in CLI; no spontaneous failure claim"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--allow-download",action="store_true")
    p.add_argument("--output",required=True)
    args=p.parse_args()
    fallback=CPUModel(CHECKPOINT,REVISION,args.allow_download)
    report=asyncio.run(evaluate(fallback))
    report.update(model=CHECKPOINT,revision=REVISION)
    with open(args.output,"w",encoding="utf-8") as f:json.dump(report,f,ensure_ascii=False,indent=2)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return 0 if report["passed"]==report["total"] else 1

if __name__=="__main__":raise SystemExit(main())
