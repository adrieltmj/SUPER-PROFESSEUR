"""Version-aware scientific evidence; numerical discrepancies are not proof."""
from collections import defaultdict
from fractions import Fraction as F
import re
from .science import digest
from .prometheus_publications import evidence

UNITS={"kg":("kg",F(1)),"g":("kg",F(1,1000)),
       "m":("m",F(1)),"cm":("m",F(1,100)),"mm":("m",F(1,1000)),
       "s":("s",F(1)),"ms":("s",F(1,1000)),
       "Pa":("Pa",F(1)),"kPa":("Pa",F(1000)),
       "J":("J",F(1)),"kJ":("J",F(1000)),"W":("W",F(1)),"K":("K",F(1))}
NUMBER=r"[+-]?[0-9]{1,12}(?:\.[0-9]{1,8})?"
LINE=re.compile(r"(?m)^([A-Za-z][A-Za-z0-9_ -]{0,59})[ \t]*=[ \t]*("+NUMBER+r")(?:[ \t]*(?:±|\+/-)[ \t]*("+NUMBER+r"))?[ \t]+("+ "|".join(sorted(UNITS,key=len,reverse=True))+r")[ \t]*$")

def conflicts(documents,owner,limit=20):
    if type(limit) is not int or not 1<=limit<=40:raise ValueError("Invalid limit")
    groups=defaultdict(list)
    for doi,(r,h) in sorted(documents._verified_records(owner).items()):
        for i,m in enumerate(LINE.finditer(r["text"])):
            if i>=40:break
            label=" ".join(m[1].casefold().split())
            unit,scale=UNITS[m[4]]
            value=F(m[2])*scale
            uncertainty=F(m[3])*scale if m[3] is not None else F(0)
            if uncertainty<0:continue
            groups[label,unit].append((doi,value-uncertainty,value+uncertainty,m[3] is not None,evidence(r,h,*m.span())))
    result=[]
    for (label,unit),items in sorted(groups.items()):
        found=None
        for left in items:
            right=next((r for r in items if r[0]!=left[0] and (left[2]<r[1] or r[2]<left[1])),None)
            if right is not None:found=(left,right);break
        if found:
            left,right=found
            result.append({"label":label,"normalized_unit":unit,
                "left_interval":[str(left[1]),str(left[2])],"right_interval":[str(right[1]),str(right[2])],
                "left_uncertainty_declared":left[3],"right_uncertainty_declared":right[3],
                "left":left[4],"right":right[4],"status":"requires_context_review",
                "contradiction_verified":False})
        if len(result)>=limit:break
    return {"candidates":result,"method":"normalized_disjoint_numeric_intervals",
            "missing_uncertainty_treated_as_point":True,"confidence_levels_compared":False,
            "experimental_context_verified":False,"scientific_claim_verified":False}

def refresh(scheduler,*,allow_network=False,max_plans=3):
    if allow_network is not True or type(max_plans) is not int or not 1<=max_plans<=3:
        raise ValueError("Explicit permission and bounded plan count required")
    results=[]
    for _ in range(max_plans):
        r=scheduler.run_due(allow_network=True)
        results.append(r)
        if r["status"]!="success":break
    data={"runs":results,"attempts":len(results),"scientific_claim_verified":False,
          "training_performed":False,"background_daemon_started":False}
    return data|{"report_sha256":digest(data)}

def teaching_candidate(review,owner,ident):
    case=review.get(owner,ident)
    challenges=[r for r in case["evidence"] if r["role"]=="challenges"]
    current=case["source_indicators"]["all_local_versions_current"]
    status="discussion_candidate" if current and case["status"]=="supported_candidate" and not challenges else "withhold"
    # Even a supported self-review is not independent scientific validation.
    data={"review_id":ident,"review_sha256":case["sha256"],"review_status":case["status"],
          "status":status,"claim":case["claim"] if status=="discussion_candidate" else None,
          "evidence":case["evidence"] if status=="discussion_candidate" else [],
          "independent_review_verified":False,"eligible_for_teaching_as_fact":False,
          "eligible_for_automatic_training":False,"scientific_claim_verified":False}
    return data|{"report_sha256":digest(data)}
