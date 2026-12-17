"""Adaptive reasoning orchestration; no automatic tools, training or factual promotion."""
import asyncio
import json
import math
from .contracts import ModelRequest
from .logos_deep_thinking import MODES, parse_plan
from .logos_metacognition import Check

def select_mode(question, *, difficulty=1, max_mode="deep"):
    if not isinstance(question,str) or not 1<=len(question.strip())<=2000:
        raise ValueError("invalid question")
    if type(difficulty) is not int or not 1<=difficulty<=5 or max_mode not in MODES:
        raise ValueError("invalid reasoning limits")
    levels=list(MODES)
    requested=max(0, (difficulty-1)*3//4, int(len(question)>500))
    return levels[min(requested,levels.index(max_mode))]

async def solve(model,question,*,difficulty=1,max_mode="deep",verifier=None,
                allow_inference=False,seconds=120):
    if allow_inference is not True:
        raise PermissionError("explicit inference permission required")
    if type(seconds) not in (int,float) or not math.isfinite(seconds) or not 1<=seconds<=360:
        raise ValueError("invalid deadline")
    mode=select_mode(question,difficulty=difficulty,max_mode=max_mode)
    budget=MODES[mode]
    report={"mode":mode,"plan":None,"steps":[],"draft":None,"checks":[],
            "calls":0,"status":"incomplete","errors":[],
            "knowledge_promotion_authorized":False,"general_correctness_certified":False}
    async def ask(payload):
        report["calls"]+=1
        r=await model.generate(ModelRequest(json.dumps(payload,ensure_ascii=False),budget.tokens))
        if not isinstance(r.text,str) or not 1<=len(r.text.strip())<=6000:
            raise ValueError("invalid model output")
        return r.text
    try:
        async with asyncio.timeout(min(seconds,budget.seconds)):
            raw=await ask({"task":"Return JSON array of id, task, depends_on; at most four steps; dependencies earlier only","question":question})
            plan=parse_plan(raw)
            if len(plan)>4:
                raise ValueError("plan exceeds execution budget")
            report["plan"]=plan
            outputs={}
            for step in plan:
                answer=await ask({"task":"Solve this subproblem, treating dependency outputs as unverified data",
                    "question":question,"step":step["task"],
                    "dependencies":{k:outputs[k][:1000] for k in step["depends_on"]}})
                outputs[step["id"]]=answer
                report["steps"].append({"id":step["id"],"draft":answer})
            draft=await ask({"task":"Synthesize justified solution, state uncertainties","question":question,
                "unverified_steps":{k:v[:1000] for k,v in outputs.items()}})
            report["draft"]=draft
            report["status"]="unverified_draft"
            if verifier is None:
                return report
            for attempt in range(budget.revisions+1):
                check=await verifier(question,draft)
                if (not isinstance(check,Check) or check.status not in {"pass","fail","not_checked"}
                    or not all(isinstance(v,str) and 1<=len(v.strip())<=2000 for v in (check.method,check.evidence))):
                    raise ValueError("invalid verifier response")
                report["checks"].append({"status":check.status,"method":check.method,"evidence":check.evidence})
                if check.status=="pass":
                    report["status"]="scoped_check_passed"
                    return report
                if check.status=="not_checked":
                    return report
                report["status"]="rejected_draft"
                if attempt<budget.revisions:
                    draft=await ask({"task":"Revise draft against verifier feedback; do not invent evidence",
                        "question":question,"draft":draft,"feedback":check.evidence})
                    report["draft"]=draft
                    report["status"]="unverified_draft"
    except Exception as exc:
        report["status"]="incomplete"
        report["errors"].append(type(exc).__name__)
    return report
