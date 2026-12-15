"""V4 controlled diagnostics for V3: wording x magnitude x language x sign.

Diagnostic only. Never train on these cases. The V3 held-out wording has
already been exposed during evaluation; this is not independent qualification.
"""
from collections import defaultdict
from fractions import Fraction
import random

from .sapiens_curriculum import generate as v1, digest
from .sapiens_curriculum_v2 import generate as v2
from .sapiens_curriculum_v3 import generate as v3, PAIRS, row, oracle
from .sapiens_training import audit_report

SEED=20261231
GROUPS_PER_CELL=8
EXPECTED_ROWS=256


def values_for(family,variant,roles):
    a,b,c=roles
    if family=="share_adjust" and variant==2:
        return [c,a,b]
    return [a,b,c]


def generate():
    rng=random.Random(SEED)
    historical={r["question"] for generator in (v1,v2,v3)
                for rows in generator().values() for r in rows}
    seen=set(historical)
    groups=[]
    for family,templates in PAIRS.items():
        for lang in ("en","fr"):
            by_variant={t[1]:t for t in templates if t[0]==lang}
            for magnitude in ("small","large"):
                lo,hi=(5,30) if magnitude=="small" else (60,90)
                accepted=0
                for _ in range(1000):
                    if accepted==GROUPS_PER_CELL:break
                    if family=="share_adjust":
                        divisor=rng.randint(2,9)
                        portion=rng.randint(lo,hi)
                        roles=(portion*divisor,divisor,rng.randint(1,portion-1))
                    else:
                        roles=tuple(rng.randint(lo,hi) for _ in range(3))
                    cases=[]
                    for variant in (0,2):
                        _,_,plus,minus,pplan,mplan=by_variant[variant]
                        vals=values_for(family,variant,roles)
                        for sign,template,good,bad in ((1,plus,pplan,mplan),(-1,minus,mplan,pplan)):
                            question=template.format(*vals)
                            if question in seen:break
                            expected=oracle(family,variant,vals,sign)
                            if expected<=0:break
                            case=row("diagnostic",family,lang,question,vals,good,bad,expected)
                            cases.append({"wording":"trained" if variant==0 else "heldout_v3",
                                          "sign":sign,"row":case})
                        else:continue
                        break
                    if len(cases)!=4 or len({c["row"]["question"] for c in cases})!=4:continue
                    # Same underlying arithmetic under both formulations.
                    for sign in (1,-1):
                        answers={c["row"]["expected"] for c in cases if c["sign"]==sign}
                        if len(answers)!=1:raise RuntimeError("Unmatched semantic roles")
                    seen.update(c["row"]["question"] for c in cases)
                    groups.append({"family":family,"language":lang,"magnitude":magnitude,
                                   "roles":list(roles),"cases":cases})
                    accepted+=1
                if accepted!=GROUPS_PER_CELL:raise RuntimeError("Diagnostic sampling exhausted")
    if sum(len(g["cases"]) for g in groups)!=EXPECTED_ROWS:
        raise RuntimeError("Unexpected diagnostic size")
    return groups


def rows(groups):
    return [c["row"] for g in groups for c in g["cases"]]


def summarize(report,groups):
    if groups!=generate():raise ValueError("Noncanonical diagnostic corpus")
    if not audit_report(report,rows(groups)):raise ValueError("Unaudited diagnostic outputs")
    cells=defaultdict(lambda:{"total":0,"correct":0})
    matched=defaultdict(lambda:{"total":0,"both_correct":0,"trained_only":0,
                                "heldout_only":0,"neither_correct":0})
    records=iter(report["records"])
    for group in groups:
        outcomes={}
        prefix=":".join(group[k] for k in ("family","language","magnitude"))
        for case in group["cases"]:
            record=next(records)
            key=prefix+":"+case["wording"]
            cells[key]["total"]+=1
            cells[key]["correct"]+=int(record["correct"])
            outcomes[(case["wording"],case["sign"])]=record["correct"]
        for sign in (1,-1):
            a,b=outcomes[("trained",sign)],outcomes[("heldout_v3",sign)]
            counts=matched[prefix]
            counts["total"]+=1
            counts["both_correct" if a and b else "trained_only" if a else
                   "heldout_only" if b else "neither_correct"]+=1
    return {"corpus_sha256":digest(groups),"total":EXPECTED_ROWS,
            "cells":dict(sorted(cells.items())),"matched_wording":dict(sorted(matched.items())),
            "scope":"diagnostic only; no independent qualification or causal inference",
            "training_permitted":False,"automatic_promotion":False}
