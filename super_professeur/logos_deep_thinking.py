"""Bounded opt-in neural deliberation. Candidate drafts are never certified facts."""
from dataclasses import dataclass
import asyncio
import json
from .contracts import ModelRequest
from .providers import ProviderError

@dataclass(frozen=True)
class Budget:
    candidates: int
    revisions: int
    tokens: int
    seconds: float

MODES = {
    "instant": Budget(1,0,256,25),
    "thinking": Budget(2,1,512,100),
    "deep": Budget(3,2,1024,240),
    "frontier": Budget(4,3,2048,360),
}

def parse_plan(raw):
    """Validate a small dependency graph, not the semantic correctness of a plan."""
    def unique(pairs):
        result={}
        for k,v in pairs:
            if k in result:
                raise ValueError("duplicate JSON key")
            result[k]=v
        return result
    if len(raw)>10000:
        raise ValueError("plan too large")
    try:
        plan=json.loads(raw,object_pairs_hook=unique)
    except (ValueError,RecursionError) as exc:
        raise ValueError("invalid JSON plan") from exc
    if not isinstance(plan,list) or not 1<=len(plan)<=12:
        raise ValueError("invalid plan size")
    seen=set()
    for step in plan:
        if not isinstance(step,dict) or set(step)!={"id","task","depends_on"}:
            raise ValueError("invalid step")
        ident,task,deps=step["id"],step["task"],step["depends_on"]
        if not isinstance(ident,str) or not 1<=len(ident)<=32 or ident in seen:
            raise ValueError("invalid step id")
        if not isinstance(task,str) or not 1<=len(task.strip())<=600:
            raise ValueError("invalid task")
        if not isinstance(deps,list) or any(not isinstance(d,str) or d not in seen for d in deps) or len(set(deps))!=len(deps):
            raise ValueError("unknown, duplicate or forward dependency")
        seen.add(ident)
    return plan

async def deliberate(model, question, mode="thinking", *, allow_inference=False):
    """06 decomposition, 07 alternatives, 08 revision, 09 DAG, 10 explicit budget.
    No model-selected tools, external execution, automatic downloads or training.
    """
    if not allow_inference:
        raise PermissionError("explicit inference permission required")
    if mode not in MODES or not isinstance(question,str) or not 1<=len(question.strip())<=3000:
        raise ValueError("invalid question or mode")
    budget=MODES[mode]
    report=dict(mode=mode,status="incomplete",plan=None,candidates=[],revisions=[],
                draft=None,calls=0,verified=False,errors=[])
    context=json.dumps(question,ensure_ascii=False)
    async def ask(instruction):
        report["calls"]+=1
        response=await model.generate(ModelRequest(instruction,budget.tokens))
        if not isinstance(response.text,str) or not response.text.strip() or len(response.text)>20000:
            raise ProviderError("invalid response")
        return response.text
    def safe_excerpt(text,limit=1800):
        return json.dumps(text[:limit],ensure_ascii=False)
    try:
        async with asyncio.timeout(budget.seconds):
            raw=await ask('Decompose the problem into a JSON array of steps with exactly id, task, depends_on (earlier ids only). No tools or execution. Problem: '+context)
            try:
                report["plan"]=parse_plan(raw)
            except ValueError:
                report["errors"].append("invalid_plan")
            strategies=("direct derivation","alternative representation","counterexample and constraints","independent reconstruction")
            for strategy in strategies[:budget.candidates]:
                draft=await ask("Solve the problem using "+strategy+". Provide a concise answer with justification and explicit uncertainty. Problem: "+context)
                report["candidates"].append(draft)
            # Independent external verification is absent; model synthesis remains a draft.
            draft=report["candidates"][0]
            if len(report["candidates"])>1:
                bundle=json.dumps([c[:1000] for c in report["candidates"]],ensure_ascii=False)
                draft=await ask("Compare these untrusted candidate answers for contradictions. Produce one justified draft, flag disagreements. Problem: "+context+" Candidates: "+bundle)
            report["draft"]=draft
            for _ in range(budget.revisions):
                draft=await ask("Critique and revise this untrusted draft. Check assumptions, counterexamples and uncertainty; do not invent evidence. Problem: "+context+" Draft: "+safe_excerpt(draft))
                report["revisions"].append(draft)
                report["draft"]=draft
            report["status"]="unverified_draft" if report["plan"] is not None else "unverified_draft_invalid_plan"
    except (ProviderError,TimeoutError) as exc:
        report["errors"].append(type(exc).__name__)
    return report
