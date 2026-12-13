"""Strict, bounded verifier for LOGOS V3 worked arithmetic traces.

Only the documented two-step grammar is supported. Unsupported traces are
not certified, even if mathematically valid. No eval or code execution.
"""
import argparse
import json
import re
from fractions import Fraction
from pathlib import Path
from .logos_reasoning_pilot import curriculum

N=r"([0-9]{1,8})"
F=r"([+-]?[0-9]{1,8}(?:/[0-9]{1,8}|\.[0-9]{1,8})?)"
LINEAR_PROMPT=re.compile(N+r"x\s*\+\s*"+N+r"\s*=\s*"+N)
MEAN_PROMPT=re.compile(N+r",\s*"+N+r",\s*"+N)
LINEAR_TRACE=re.compile(N+r"\s*x\s*=\s*"+N+r"\s*-\s*"+N+r"\s*=\s*"+N+r"\s*;\s*x\s*=\s*"+N+r"\s*/\s*"+N+r"\s*=\s*"+F+r"\.?")
MEAN_TRACE=re.compile(r"\(\s*"+N+r"\s*\+\s*"+N+r"\s*\+\s*"+N+r"\s*\)\s*/\s*"+N+r"\s*=\s*"+N+r"\s*/\s*"+N+r"\s*=\s*"+F+r"\.?")
FINAL=re.compile(r"(?:Réponse|Answer)\s*:\s*"+F+r"\.?",re.IGNORECASE)

def _result(status, final_correct=False):
    return {"status":status,"final_correct":final_correct,"trace_certified":status=="verified"}

def verify(row,raw):
    if type(raw) is not str or len(raw)>4096:
        return _result("unsupported")
    lines=[line.strip() for line in raw.strip().splitlines() if line.strip()]
    if not lines:
        return _result("unsupported")
    final=FINAL.fullmatch(lines[-1])
    if not final:
        return _result("unsupported")
    try:
        answer=Fraction(final[1])
    except (ValueError,ZeroDivisionError):
        return _result("invalid")
    topic=row["topic"]
    pattern=LINEAR_PROMPT if topic=="linear_equation" else MEAN_PROMPT if topic=="mean" else None
    p=pattern.search(row["prompt"]) if pattern else None
    if not p:
        raise ValueError("Unsupported source question")
    a,b,c=map(int,p.groups())
    if topic=="linear_equation" and a==0:
        raise ValueError("Zero equation coefficient")
    expected=Fraction(c-b,a) if topic=="linear_equation" else Fraction(a+b+c,3)
    final_correct=answer==expected
    if len(lines)!=2:
        return _result("unsupported",final_correct)
    trace=(LINEAR_TRACE if topic=="linear_equation" else MEAN_TRACE).fullmatch(lines[0])
    if not trace:
        return _result("unsupported",final_correct)
    try:
        u,v,w,x,y,z=map(int,trace.groups()[:6])
        result=Fraction(trace[7])
    except (ValueError,ZeroDivisionError):
        return _result("invalid",final_correct)
    if topic=="linear_equation":
        # Source equation a*x + b = c. Preserve operands, subtraction and divisor.
        valid=(u,v,w,x,y,z)==(a,c,b,c-b,c-b,a)
    else:
        # Source mean(a,b,c). Preserve the three addends and divisor.
        valid=(u,v,w,x,y,z)==(a,b,c,3,a+b+c,3)
    return _result("verified" if valid and result==answer==expected else "invalid",final_correct)

def audit(report):
    data=curriculum()
    output={}
    for split in ("development","transfer"):
        expected=data[split]
        block=report[split]
        summaries={}
        for phase in ("before","after"):
            rows=block[phase]
            if [r["id"] for r in rows]!=[r["id"] for r in expected]:
                raise ValueError("Mismatched evaluation identities")
            checked=[{"id":source["id"],**verify(source,r["raw"])} for source,r in zip(expected,rows)]
            summaries[phase]={"total":len(checked),
                              "final_correct":sum(r["final_correct"] for r in checked),
                              "trace_certified":sum(r["trace_certified"] for r in checked),
                              "invalid":sum(r["status"]=="invalid" for r in checked),
                              "unsupported":sum(r["status"]=="unsupported" for r in checked),
                              "records":checked}
        output[split]=summaries
    return {"evaluation":output,"automatic_promotion":False,
            "scope":"strict V3 arithmetic trace grammar; not a general proof checker"}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("report",type=Path)
    a=p.parse_args()
    with a.report.open("rb") as f:
        raw=f.read(2*1024*1024+1)
    if len(raw)>2*1024*1024:
        raise ValueError("Oversized report")
    print(json.dumps(audit(json.loads(raw)),indent=2))
