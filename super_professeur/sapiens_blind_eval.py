"""Commitment-based operator-held evaluation; no independence attestation."""
from collections import Counter
from .science import digest
from .math_tools import rational
from .sapiens_unified import build,normalized
from .sapiens_expanded import generate

def validate_suite(suite):
    if not isinstance(suite,dict) or set(suite)!={"name","source","cases"} or any(not isinstance(suite[k],str) or not 1<=len(suite[k])<=300 for k in ("name","source")):
        raise ValueError("Invalid suite")
    cases=suite["cases"]
    if not isinstance(cases,list) or not 1<=len(cases)<=500:raise ValueError("Expected 1–500 cases")
    ids=set();prompts=set()
    for c in cases:
        if not isinstance(c,dict) or set(c)!={"id","domain","prompt","answer","unit"} or any(not isinstance(v,str) or not 1<=len(v)<=2000 for v in c.values()):
            raise ValueError("Invalid case")
        key=normalized(c["prompt"])
        if c["id"] in ids or key in prompts:raise ValueError("Duplicate case")
        ids.add(c["id"]);prompts.add(key);rational(c["answer"])
    return cases

def commit(suite):
    cases=validate_suite(suite)
    rows,original,_=build()
    known={normalized(r["prompt"]) for items in rows.values() for r in items}
    known.update(normalized(r.get("question",r.get("prompt",""))) for r in original.values())
    known.update(normalized(r["prompt"]) for items in generate().values() for r in items)
    if any(normalized(c["prompt"]) in known for c in cases):raise ValueError("Known prompt overlap")
    public=[{k:c[k] for k in ("id","domain","prompt","unit")} for c in cases]
    return {"suite_sha256":digest(suite),"prompts_sha256":digest(public),"prompts":public,
            "declared_source":suite["source"],"independent_provenance_verified":False}

def grade(suite,commitment,outputs):
    expected=commit(suite)
    if expected!=commitment:raise ValueError("Suite commitment mismatch")
    if not isinstance(outputs,list) or len(outputs)!=len(suite["cases"]):raise ValueError("Complete outputs required")
    found={}
    for r in outputs:
        if not isinstance(r,dict) or set(r)!={"id","answer","unit"} or any(not isinstance(v,str) or len(v)>2000 for v in r.values()) or r["id"] in found:raise ValueError("Invalid output")
        found[r["id"]]=r
    if set(found)!={c["id"] for c in suite["cases"]}:raise ValueError("Unexpected IDs")
    domains={}
    for c in suite["cases"]:
        a=found[c["id"]];group=domains.setdefault(c["domain"],Counter())
        group["total"]+=1
        try:ok=a["unit"]==c["unit"] and rational(a["answer"])==rational(c["answer"])
        except ValueError:ok=False
        group["correct"]+=int(ok)
    return {"suite_sha256":expected["suite_sha256"],"outputs_sha256":digest(outputs),
            "domains":{k:dict(v) for k,v in domains.items()},"total":len(found),
            "correct":sum(v["correct"] for v in domains.values()),"independent_execution_verified":False,
            "independent_provenance_verified":False,"deployment_allowed":False}
