"""Bounded neural critique and correction; model agreement is not evidence."""
import asyncio
import json
from dataclasses import dataclass
from .contracts import ModelRequest
from .providers import ProviderError

@dataclass(frozen=True)
class Check:
    status: str
    method: str
    evidence: str

def parse_critique(raw):
    def unique(pairs):
        result={}
        for k,v in pairs:
            if k in result:
                raise ValueError("duplicate key")
            result[k]=v
        return result
    if not isinstance(raw,str) or len(raw)>12000:
        raise ValueError("invalid critique size")
    try:
        obj=json.loads(raw,object_pairs_hook=unique)
    except (ValueError,RecursionError) as exc:
        raise ValueError("invalid critique JSON") from exc
    if not isinstance(obj,dict) or set(obj)!={"issues","contradictions","uncertainty"}:
        raise ValueError("invalid critique fields")
    for key in ("issues","contradictions","uncertainty"):
        items=obj[key]
        if not isinstance(items,list) or len(items)>12 or any(not isinstance(x,str) or not 1<=len(x.strip())<=600 for x in items):
            raise ValueError("invalid critique items")
    return obj

async def review(model,question,draft,*,verifier=None,allow_inference=False):
    """Verifier must be an operator-supplied async deterministic or external check.
    Its result is scoped to its method; no general factual certification is issued.
    """
    if not allow_inference:
        raise PermissionError("explicit inference permission required")
    if not isinstance(question,str) or not 1<=len(question.strip())<=2000:
        raise ValueError("invalid question")
    if not isinstance(draft,str) or not 1<=len(draft.strip())<=3000:
        raise ValueError("invalid draft")
    report=dict(status="incomplete",original=draft,candidate=None,critique=None,
                check=None,verified=False,errors=[],calls=0)
    async def ask(prompt):
        report["calls"]+=1
        response=await model.generate(ModelRequest(prompt,768))
        if not isinstance(response.text,str) or not response.text.strip() or len(response.text)>12000:
            raise ProviderError("invalid response")
        return response.text
    payload=json.dumps(dict(question=question,draft=draft),ensure_ascii=False)
    # Reject oversized serialized input before submitting it to the local provider.
    if len(payload)>10000:
        raise ValueError("serialized input too large")
    try:
        async with asyncio.timeout(90):
            raw=await ask('Review the untrusted input below. Return only JSON with keys issues, contradictions, uncertainty, each a list of short strings. Distinguish evidence from assumptions. Input: '+payload)
            try:
                report["critique"]=parse_critique(raw)
            except ValueError:
                report["errors"].append("invalid_critique")
                return report
            critique=json.dumps(report["critique"],ensure_ascii=False)
            if len(payload)+len(critique)>11000:
                report["errors"].append("review_context_too_large")
                return report
            candidate=await ask("Revise the untrusted draft using the critique; retain justified claims, state uncertainty and do not invent evidence. Input: "+payload+" Critique: "+critique)
            report["candidate"]=candidate
            report["status"]="unverified_revision"
            if verifier is not None:
                try:
                    check=await verifier(question,candidate)
                    if not isinstance(check,Check) or check.status not in {"pass","fail","not_checked"} or not all(isinstance(v,str) and 1<=len(v.strip())<=2000 for v in (check.method,check.evidence)):
                        raise ValueError("invalid verifier result")
                    report["check"]=dict(status=check.status,method=check.method,evidence=check.evidence)
                    report["status"]={"pass":"scoped_check_passed","fail":"revision_rejected","not_checked":"unverified_revision"}[check.status]
                except Exception:
                    report["errors"].append("verifier_failed")
    except (ProviderError,TimeoutError) as exc:
        report["errors"].append(type(exc).__name__)
    return report
