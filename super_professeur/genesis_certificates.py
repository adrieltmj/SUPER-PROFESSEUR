"""GENESIS IX: separate mathematical certificate checker.

Standard library only; does not import or execute the hypothesis producers.
Checks the declared mathematical result, not provenance or empirical truth.
"""
import argparse
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import re

class CertificateError(ValueError):
    pass

def require(condition,message):
    if not condition:raise CertificateError(message)

def checksum(data):
    return sha256(json.dumps(data,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()).hexdigest()

def number(v,*,input_value=False):
    require(isinstance(v,str) and len(v)<=1024 and re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]+)?|[0-9]+/[0-9]+)",v),"Invalid rational")
    try:q=Fraction(v)
    except (ValueError,ZeroDivisionError) as exc:raise CertificateError("Invalid rational") from exc
    if input_value:require(abs(q.numerator)<=10**6 and q.denominator<=10**6,"Input rational outside bounds")
    return q

def interval(raw,*,input_value=False):
    require(isinstance(raw,list) and len(raw)==2,"Expected interval")
    a,b=[number(v,input_value=input_value) for v in raw]
    require(a<=b,"Reversed interval")
    return a,b

def box(raw,n,*,input_value=False):
    require(isinstance(raw,list) and len(raw)==n,"Wrong box dimension")
    return tuple(interval(v,input_value=input_value) for v in raw)

def polynomial(raw,n):
    require(isinstance(raw,list) and 1<=len(raw)<=24,"Invalid polynomial size")
    combined={}
    for t in raw:
        require(isinstance(t,dict) and set(t)=={"powers","coefficient"},"Malformed term")
        p=t["powers"]
        require(isinstance(p,list) and len(p)==n and all(type(v) is int and 0<=v<=4 for v in p) and sum(p)<=4,"Invalid powers")
        k=tuple(p)
        combined[k]=combined.get(k,Fraction(0))+number(t["coefficient"],input_value=True)
    return tuple(sorted((p,c) for p,c in combined.items() if c))

def relation(raw,n):
    require(isinstance(raw,dict) and set(raw)=={"relation","terms"} and raw["relation"] in ("ge","le","eq"),"Invalid relation")
    return raw["relation"],polynomial(raw["terms"],n)

def point_value(poly,x):
    total=Fraction(0)
    for powers,coefficient in poly:
        term=coefficient
        for v,p in zip(x,powers):
            term*=v**p
        total+=term
    return total

def bounds(poly,domain):
    # Independent enclosure: enumerate extrema of each powered coordinate,
    # then all products of those extrema; sum the term minima and maxima.
    lo=hi=Fraction(0)
    for powers,c in poly:
        ranges=[]
        for (a,b),p in zip(domain,powers):
            values={a**p,b**p}
            if p and a<=0<=b:values.add(Fraction(0))
            ranges.append((min(values),max(values)))
        terms=[]
        for corner in product(*ranges):
            v=c
            for x in corner:v*=x
            terms.append(v)
        lo+=min(terms);hi+=max(terms)
    return lo,hi

def holds(kind,v):
    return v>=0 if kind=="ge" else v<=0 if kind=="le" else v==0

def impossible(kind,span):
    a,b=span
    return b<0 if kind=="ge" else a>0 if kind=="le" else not a<=0<=b

def always(kind,span):
    a,b=span
    return a>=0 if kind=="ge" else b<=0 if kind=="le" else a==b==0

def checked_point(raw,domain,constraints):
    require(isinstance(raw,list) and len(raw)==len(domain),"Invalid witness dimension")
    x=tuple(number(v) for v in raw)
    require(all(a<=v<=b for v,(a,b) in zip(x,domain)),"Witness outside domain")
    values=[point_value(p,x) for _,p in constraints]
    require(all(holds(r,v) for (r,_),v in zip(constraints,values)),"Witness violates constraint")
    return x,values

def partition(domain,raw,max_depth):
    require(isinstance(raw,list) and 1<=len(raw)<=128,"Invalid partition size")
    leaves={}
    for leaf in raw:
        require(isinstance(leaf,dict),"Invalid leaf")
        region=box(leaf.get("box"),len(domain))
        require(region not in leaves,"Duplicate certificate box")
        leaves[region]=leaf
    # Reconstruct the complete binary subdivision from the original domain.
    # No volume-only shortcut (would miss degenerate boxes or overlaps).
    remaining=set(leaves)
    def cover(region,depth):
        if region in remaining:
            remaining.remove(region)
            return
        require(depth<max_depth and any(a<b for a,b in region),"Missing partition leaf")
        axis=max(range(len(region)),key=lambda i:region[i][1]-region[i][0])
        a,b=region[axis];m=(a+b)/2
        left=list(region);right=list(region)
        left[axis]=(a,m);right[axis]=(m,b)
        # Each child must contain at least one still-unconsumed leaf.
        for child in (tuple(left),tuple(right)):
            require(any(all(a<=c<=d<=b for (a,b),(c,d) in zip(child,leaf)) for leaf in remaining),"Incomplete partition")
            cover(child,depth+1)
    cover(domain,0)
    require(not remaining,"Extraneous or overlapping certificate boxes")
    return leaves

def request_parts(req,mode):
    require(isinstance(req,dict),"Missing request")
    fields={"domain","assumptions","claim"} if mode=="falsification" else {"domain","constraints","objective","sense","tolerance","feasible_points"}
    require(set(req)==fields,"Invalid request fields")
    raw=req["domain"]
    require(isinstance(raw,list) and 1<=len(raw)<=4,"Invalid dimension")
    n=len(raw);domain=box(raw,n,input_value=True)
    raw=req["assumptions" if mode=="falsification" else "constraints"]
    require(isinstance(raw,list) and len(raw)<=4,"Invalid constraint count")
    constraints=[relation(v,n) for v in raw]
    return domain,constraints

def constraint_bounds(leaf,key,constraints,region):
    actual=[bounds(p,region) for _,p in constraints]
    raw=leaf.get(key)
    require(isinstance(raw,list) and len(raw)==len(actual),"Wrong constraint bounds count")
    require([interval(v) for v in raw]==actual,"Incorrect constraint bounds")
    return any(impossible(r,s) for (r,_),s in zip(constraints,actual))

def verify_falsification(report,req):
    domain,constraints=request_parts(req,"falsification")
    claim=relation(req["claim"],len(domain))
    status=report.get("status")
    witness=report.get("counterexample")
    feasible=report.get("feasible_point")
    if feasible is not None:checked_point(feasible,domain,constraints)
    proof=False;refuted=False
    if status=="counterexample_verified":
        require(isinstance(witness,dict),"Missing counterexample")
        x,values=checked_point(witness.get("point"),domain,constraints)
        v=point_value(claim[1],x)
        require(not holds(claim[0],v),"Point does not refute claim")
        require(witness.get("assumptions_satisfied") is True and witness.get("claim_satisfied") is False,"Wrong witness flags")
        raw=witness.get("assumption_values")
        require(isinstance(raw,list) and [number(k) for k in raw]==values and number(witness.get("claim_value"))==v,"Wrong witness values")
        refuted=True
        scope="counterexample_only"
    else:
        require(witness is None,"Unexpected counterexample")
        leaves=partition(domain,report.get("certificate_leaves"),7)
        unresolved=0;excluded=0
        for region,leaf in leaves.items():
            impossible_here=constraint_bounds(leaf,"assumption_bounds",constraints,region)
            bound=bounds(claim[1],region)
            require(interval(leaf.get("claim_bounds"))==bound,"Incorrect claim bounds")
            kind=leaf.get("classification")
            if kind=="assumptions_excluded":
                require(impossible_here,"Unjustified exclusion");excluded+=1
            elif kind=="claim_enclosed_true":require(always(claim[0],bound),"Unproved leaf")
            elif kind=="unresolved":unresolved+=1
            else:raise CertificateError("Unknown leaf classification")
        if unresolved:expected="inconclusive"
        elif excluded==len(leaves):
            require(feasible is None,"Feasible witness contradicts exclusion")
            expected="assumptions_infeasible_on_domain"
        elif feasible is None:expected="conditional_property_proved_feasibility_unverified";proof=True
        else:expected="property_proved_on_declared_domain";proof=True
        require(status==expected,"Incorrect falsification conclusion")
        require(report.get("search",{}).get("complete_partition_certificate") is (not unresolved),"Incorrect certificate flag")
        scope="complete_partition"
    require(report.get("conditional_mathematical_proof") is proof and report.get("mathematical_refutation") is refuted,"Incorrect mathematical flags")
    return {"scope":scope,"status":status,"mathematical_proof":proof,"mathematical_refutation":refuted}

def verify_optimization(report,req):
    domain,constraints=request_parts(req,"optimization")
    sense=req["sense"]
    require(sense in ("minimize","maximize") and report.get("sense")==sense,"Wrong objective sense")
    sign=1 if sense=="minimize" else -1
    require(type(report.get("certificate_objective_sign")) is int and report["certificate_objective_sign"]==sign,"Wrong objective sign")
    objective=tuple((p,c*sign) for p,c in polynomial(req["objective"],len(domain)))
    tolerance=number(req["tolerance"],input_value=True)
    require(tolerance>=0,"Negative tolerance")
    seeds=req["feasible_points"]
    require(isinstance(seeds,list) and len(seeds)<=16,"Invalid seeds")
    seen=set()
    for raw in seeds:
        x,_=checked_point(raw,domain,constraints)
        require(x not in seen,"Duplicate seed")
        seen.add(x)
    raw=report.get("best_feasible_point");best=None
    if raw is not None:
        x,_=checked_point(raw,domain,constraints)
        best=point_value(objective,x)
        require(number(report.get("best_feasible_objective"))==sign*best,"Wrong incumbent objective")
    else:require(report.get("best_feasible_objective") is None and not seeds,"Missing feasible incumbent")
    for x in seen:require(best is not None and best<=point_value(objective,x),"Incumbent worse than supplied seed")
    leaves=partition(domain,report.get("certificate_leaves"),12)
    active=[]
    for region,leaf in leaves.items():
        excluded=constraint_bounds(leaf,"constraint_bounds",constraints,region)
        bound=bounds(objective,region)
        require(interval(leaf.get("objective_bounds_transformed"))==bound,"Incorrect objective bounds")
        kind=leaf.get("classification")
        if kind=="infeasible_interval":require(excluded,"Unjustified infeasibility")
        elif kind=="cannot_improve_incumbent":require(best is not None and bound[0]>=best,"Unjustified pruning")
        elif kind in ("open_bound","depth_or_width_limit"):active.append(bound[0])
        else:raise CertificateError("Unknown leaf classification")
    if best is not None:active.append(best)
    lower=min(active) if active else None
    gap=None if best is None else best-lower
    if best is None:expected="infeasible_on_declared_domain" if lower is None else "no_feasible_witness"
    else:expected="exact_optimum_certified" if gap==0 else "tolerance_certified" if gap<=tolerance else "bounded_approximation"
    def s(v):return None if v is None else str(v)
    natural={"lower":s(lower if sign==1 else None if best is None else -best),
             "upper":s(best if sign==1 else None if lower is None else -lower)}
    require(report.get("optimum_bounds")==natural and report.get("absolute_optimality_gap")==s(gap),"Wrong optimum bracket or gap")
    require(report.get("status")==expected,"Incorrect optimization conclusion")
    exact=expected=="exact_optimum_certified"
    require(report.get("mathematical_optimum_certified") is exact and report.get("within_declared_optimality_tolerance") is (expected in ("exact_optimum_certified","tolerance_certified")),"Incorrect optimum flags")
    return {"scope":"complete_partition_and_incumbent","status":expected,"optimum_bounds":natural,"absolute_optimality_gap":s(gap),"exact_optimum":exact}

def verify(report):
    require(isinstance(report,dict) and "sha256" in report and "request" in report,"Invalid certificate")
    require(checksum({k:v for k,v in report.items() if k!="sha256"})==report["sha256"],"Report checksum mismatch")
    req=report["request"]
    require(checksum(req)==report.get("request_sha256"),"Request checksum mismatch")
    protocol=report.get("protocol")
    common=("scientific_discovery_verified","independently_validated","eligible_for_teaching_as_empirical_fact")
    require(all(report.get(k) is False for k in common),"Unsupported empirical claim")
    if protocol=="genesis-falsification-v1":
        require(report.get("physical_validation") is False,"Unsupported physical claim")
        result=verify_falsification(report,req)
    elif protocol=="genesis-optimization-v1":
        require(report.get("physical_feasibility_verified") is False,"Unsupported physical claim")
        result=verify_optimization(report,req)
    else:raise CertificateError("Unsupported certificate protocol")
    return {"certificate_checked":True,"source_sha256":report["sha256"],"result":result,
            "separate_implementation":True,"producer_reexecuted":False,"external_independent_review":False,
            "empirical_validation":False,"authenticity_verified":False,
            "limitations":"Checks mathematical conclusions and necessary certificate fields, not every diagnostic counter or narrative field."}

def unique_object(pairs):
    result={}
    for key,value in pairs:
        require(key not in result,"Duplicate JSON key")
        result[key]=value
    return result

def reject_constant(value):
    raise CertificateError("Nonfinite JSON constant")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("report",type=Path);p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    if args.report.stat().st_size>2*1024*1024:p.error("Certificate exceeds 2 MiB")
    try:
        report=json.loads(args.report.read_text(encoding="utf-8"),object_pairs_hook=unique_object,parse_constant=reject_constant)
        result=verify(report)
    except (ValueError,TypeError,KeyError,RecursionError) as exc:p.exit(1,"Certificate rejected: "+str(exc)+"\n")
    with args.output.open("x",encoding="utf-8") as f:json.dump(result,f,ensure_ascii=False,indent=2)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0

if __name__=="__main__":raise SystemExit(main())
