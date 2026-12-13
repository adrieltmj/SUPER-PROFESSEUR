"""GENESIS VI: exact bounded polynomial falsification and interval certificates.

Claims and assumptions are polynomial relations to zero on a closed rational box.
An unresolved search is neither a proof nor a refutation.
"""
import argparse
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
from .genesis_discovery import bounded_number, monomial
from .science import digest

VERSION="genesis-falsification-v1"
MAX_BOXES=255
MAX_DEPTH=7
MAX_TERMS=24
RELATIONS=("ge","le","eq")

def parse_relation(value,n):
    if not isinstance(value,dict) or set(value)!={"relation","terms"} or value["relation"] not in RELATIONS:
        raise ValueError("Expected polynomial relation ge, le or eq to zero")
    terms=value["terms"]
    if not isinstance(terms,list) or not 1<=len(terms)<=MAX_TERMS:
        raise ValueError("Polynomial term count outside bounds")
    coefficients={}
    for term in terms:
        if not isinstance(term,dict) or set(term)!={"powers","coefficient"}:
            raise ValueError("Invalid polynomial term")
        p=term["powers"]
        if not isinstance(p,list) or len(p)!=n or any(type(v) is not int or not 0<=v<=4 for v in p) or sum(p)>4:
            raise ValueError("Polynomial degree exceeds bounds")
        p=tuple(p)
        coefficients[p]=coefficients.get(p,Fraction(0))+bounded_number(term["coefficient"])
    return value["relation"],tuple(sorted((p,c) for p,c in coefficients.items() if c))

def parse(request):
    if not isinstance(request,dict) or set(request)!={"domain","assumptions","claim"}:
        raise ValueError("Invalid falsification request")
    domain=request["domain"]
    if not isinstance(domain,list) or not 1<=len(domain)<=4:
        raise ValueError("Use one to four variables")
    box=[]
    for interval in domain:
        if not isinstance(interval,list) or len(interval)!=2:
            raise ValueError("Expected closed interval")
        lo,hi=map(bounded_number,interval)
        if lo>hi:raise ValueError("Reversed interval")
        box.append((lo,hi))
    assumptions=request["assumptions"]
    if not isinstance(assumptions,list) or len(assumptions)>4:
        raise ValueError("At most four assumptions")
    return tuple(box),[parse_relation(v,len(box)) for v in assumptions],parse_relation(request["claim"],len(box))

def power_range(lo,hi,p):
    if p==0:return Fraction(1),Fraction(1)
    a,b=lo**p,hi**p
    return (Fraction(0) if p%2==0 and lo<=0<=hi else min(a,b),max(a,b))

def multiply(a,b):
    values=[x*y for x in a for y in b]
    return min(values),max(values)

def enclosure(poly,box):
    lo=hi=Fraction(0)
    for powers,c in poly:
        span=(c,c)
        for (a,b),p in zip(box,powers):span=multiply(span,power_range(a,b,p))
        lo+=span[0];hi+=span[1]
    return lo,hi

def interval_truth(relation,span):
    lo,hi=span
    if relation=="ge":return True if lo>=0 else False if hi<0 else None
    if relation=="le":return True if hi<=0 else False if lo>0 else None
    return True if lo==hi==0 else False if hi<0 or lo>0 else None

def truth(relation,value):
    if relation=="ge":return value>=0
    if relation=="le":return value<=0
    return value==0

def evaluate(poly,x):
    value=sum((c*monomial(x,p) for p,c in poly),Fraction(0))
    # A second evaluation uses repeated multiplication, not exponentiation.
    check=Fraction(0)
    for powers,c in poly:
        term=c
        for coordinate,p in zip(x,powers):
            for _ in range(p):term*=coordinate
        check+=term
    if check!=value:raise RuntimeError("Exact evaluation cross-check failed")
    return value

def box_json(box):
    return [[str(lo),str(hi)] for lo,hi in box]

def find(request):
    domain,assumptions,claim=parse(request)
    pending=[(domain,0)]
    leaves=[];visited=0;checked=0;feasible=None;witness=None
    while pending and visited<MAX_BOXES:
        box,depth=pending.pop()
        visited+=1
        spans=[enclosure(p,box) for _,p in assumptions]
        claim_span=enclosure(claim[1],box)
        assessment=[interval_truth(r,s) for (r,_),s in zip(assumptions,spans)]
        state=interval_truth(claim[0],claim_span)
        if False in assessment:
            classification="assumptions_excluded"
        else:
            classification=None
            mid=tuple((lo+hi)/2 for lo,hi in box)
            # Test midpoint and all corners. Duplicate points within the box are removed.
            for point in dict.fromkeys([mid,*product(*[(lo,hi) for lo,hi in box])]):
                checked+=1
                values=[evaluate(p,point) for _,p in assumptions]
                if not all(truth(r,v) for (r,_),v in zip(assumptions,values)):continue
                if feasible is None:feasible=[str(v) for v in point]
                value=evaluate(claim[1],point)
                if not truth(claim[0],value):
                    witness={"point":[str(v) for v in point],"assumption_values":[str(v) for v in values],
                             "claim_value":str(value),"assumptions_satisfied":True,"claim_satisfied":False}
                    break
            if witness is not None:break
            if state is True:classification="claim_enclosed_true"
            else:
                axis=max(range(len(box)),key=lambda i:box[i][1]-box[i][0])
                lo,hi=box[axis]
                # Reserve budget for pending leaves and both children.
                if depth>=MAX_DEPTH or lo==hi or visited+len(pending)+2>MAX_BOXES:
                    classification="unresolved"
                else:
                    mid=(lo+hi)/2
                    left=list(box);right=list(box)
                    left[axis]=(lo,mid);right[axis]=(mid,hi)
                    pending.append((tuple(right),depth+1));pending.append((tuple(left),depth+1))
                    continue
        leaves.append({"box":box_json(box),"classification":classification,
                       "assumption_bounds":[[str(a),str(b)] for a,b in spans],
                       "claim_bounds":[str(v) for v in claim_span]})
    unresolved=sum(r["classification"]=="unresolved" for r in leaves)+len(pending)
    if witness is not None:status="counterexample_verified"
    elif unresolved:status="inconclusive"
    elif all(r["classification"]=="assumptions_excluded" for r in leaves):status="assumptions_infeasible_on_domain"
    elif feasible is None:status="conditional_property_proved_feasibility_unverified"
    else:status="property_proved_on_declared_domain"
    result={"protocol":VERSION,"request":request,"request_sha256":digest(request),
            "status":status,"counterexample":witness,"feasible_point":feasible,
            "search":{"visited_boxes":visited,"tested_points":checked,"maximum_boxes":MAX_BOXES,
                      "maximum_depth":MAX_DEPTH,"unresolved_boxes":unresolved,
                      "complete_partition_certificate":witness is None and not pending and not unresolved},
            "certificate_leaves":leaves,
            "conditional_mathematical_proof":status in ("property_proved_on_declared_domain","conditional_property_proved_feasibility_unverified"),
            "mathematical_refutation":witness is not None,
            "physical_validation":False,"scientific_discovery_verified":False,"independently_validated":False,
            "eligible_for_teaching_as_empirical_fact":False,
            "method_for_learner":["Énoncer les hypothèses et le domaine de validité avant de tester la propriété.",
                                  "Réduire l'expression à une relation polynomiale à zéro.",
                                  "Évaluer exactement les points admissibles et vérifier chaque contre-exemple par substitution.",
                                  "Encadrer chaque monôme sur un intervalle fermé et additionner les bornes.",
                                  "Subdiviser les régions indéterminées sans dépasser le budget déclaré.",
                                  "Distinguer preuve conditionnelle, réfutation, hypothèses impossibles et recherche inconclusive.",
                                  "Pour une affirmation physique, compléter cette analyse par des mesures indépendantes."],
            "limitations":["Polynômes rationnels de degré total quatre au plus, une à quatre variables, au plus quatre hypothèses.",
                           "Intervalles conservateurs; les dépendances entre monômes peuvent empêcher une preuve vraie.",
                           "Une absence de contre-exemple dans le budget ne constitue pas une preuve.",
                           "Les hypothèses mathématiques sont fournies; aucune validité physique ni nouveauté n'est établie."]}
    result["sha256"]=digest(result)
    return result

def reproduce(report):
    if not isinstance(report,dict) or not {"request","sha256"}<=report.keys():
        raise ValueError("Invalid report")
    if digest({k:v for k,v in report.items() if k!="sha256"})!=report["sha256"]:
        raise ValueError("Report checksum mismatch")
    rerun=find(report["request"])
    return {"matches":rerun==report,"sha256":rerun["sha256"],"independent_verification":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("request",type=Path);p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    if args.request.stat().st_size>65536:p.error("Input exceeds 64 KiB")
    result=find(json.loads(args.request.read_text(encoding="utf-8")))
    with args.output.open("x",encoding="utf-8") as f:json.dump(result,f,ensure_ascii=False,indent=2)
    print(json.dumps({k:result[k] for k in ("status","counterexample","search","sha256")},indent=2))
    return 0

if __name__=="__main__":raise SystemExit(main())
