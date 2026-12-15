"""Operator-held typed problem evaluation; commitment does not attest independence."""
from collections import Counter
from .logos_strategy import solve
from .science import digest
from .math_tools import rational

def commit(cases):
    if not isinstance(cases,list) or not 1<=len(cases)<=100:raise ValueError("Expected 1–100 cases")
    ids=set();prompts=set();public=[]
    for c in cases:
        if not isinstance(c,dict) or set(c)!={"id","inputs","expected","unit"} or not isinstance(c["id"],str) or not 1<=len(c["id"])<=80 or c["id"] in ids:
            raise ValueError("Invalid case identity")
        if not isinstance(c["inputs"],dict) or not 1<=len(c["inputs"])<=16 or any(not isinstance(k,str) or len(k)>40 or not isinstance(v,str) or len(v)>64 for k,v in c["inputs"].items()):
            raise ValueError("Invalid inputs")
        if not isinstance(c["expected"],dict) or set(c["expected"]) not in ({"value"},{"x","y"}) or not isinstance(c["unit"],str) or not 1<=len(c["unit"])<=30:raise ValueError("Invalid expected answer")
        for v in c["expected"].values():rational(v)
        key=digest(c["inputs"])
        if key in prompts:raise ValueError("Duplicate problem")
        prompts.add(key);ids.add(c["id"]);public.append({"id":c["id"],"inputs":c["inputs"]})
    return {"suite_sha256":digest(cases),"public_sha256":digest(public),"public_cases":public,"independent_provenance_verified":False}

def evaluate(cases,commitment):
    if commit(cases)!=commitment:raise ValueError("Commitment mismatch")
    records=[];counts=Counter()
    for c in cases:
        try:r=solve(c["inputs"])
        except ValueError:r={"status":"abstained","answer":None}
        answer=r.get("answer")
        ok=answer is not None and r.get("unit")==c["unit"] and set(answer)==set(c["expected"]) and all(rational(answer[k])==rational(v) for k,v in c["expected"].items())
        status="correct" if ok else "abstained" if answer is None else "incorrect"
        counts[status]+=1;records.append({"id":c["id"],"status":status,"result":r})
    result={"suite_sha256":commitment["suite_sha256"],"total":len(cases),"counts":dict(counts),"records":records,
            "independent_evaluation_verified":False,"general_expert_quality_certified":False}
    return result|{"report_sha256":digest(result)}
