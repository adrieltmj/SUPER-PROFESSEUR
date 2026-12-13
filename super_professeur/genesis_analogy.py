"""SUPREME VIII: exact structural analogies between normalized polynomial ODEs.

Search a finite family of invertible signed coordinate scalings, permutations
and positive time scalings. Mathematical equivalence is not physical equivalence.
"""
import argparse
from fractions import Fraction
from itertools import permutations,product
import json
from math import prod
from pathlib import Path
from .genesis_discovery import bounded_number
from .genesis_falsification import parse_relation
from .genesis_certificates import checksum,unique_object,reject_constant

VERSION="genesis-structural-analogy-v1"
MAX_MAPPINGS=5832
MAX_EXAMPLES=8

def system(raw):
    if not isinstance(raw,dict) or set(raw)!={"discipline","domain","initial","field"}:
        raise ValueError("Invalid system declaration")
    label=raw["discipline"]
    if not isinstance(label,str) or not label.strip() or len(label)>100:raise ValueError("Invalid discipline label")
    domain=raw["domain"]
    if not isinstance(domain,list) or not 1<=len(domain)<=4:raise ValueError("Use one to four normalized variables")
    n=len(domain);box=[]
    for span in domain:
        if not isinstance(span,list) or len(span)!=2:raise ValueError("Invalid domain interval")
        lo,hi=map(bounded_number,span)
        if lo>hi:raise ValueError("Reversed interval")
        box.append((lo,hi))
    initial=raw["initial"]
    if not isinstance(initial,list) or len(initial)!=n:raise ValueError("Invalid initial state")
    initial=tuple(map(bounded_number,initial))
    if not all(lo<=v<=hi for v,(lo,hi) in zip(initial,box)):raise ValueError("Initial state outside domain")
    field=raw["field"]
    if not isinstance(field,list) or len(field)!=n:raise ValueError("One polynomial per state")
    polys=[]
    for terms in field:
        _,p=parse_relation({"relation":"eq","terms":terms},n)
        if any(sum(powers)>3 for powers,_ in p):raise ValueError("Polynomial degree at most three")
        polys.append(p)
    return tuple(box),initial,tuple(polys)

def options(raw,positive=False):
    if not isinstance(raw,list) or not 1<=len(raw)<=3:raise ValueError("One to three declared scales required")
    values=[bounded_number(v) for v in raw]
    if len(set(values))!=len(values) or any(v==0 or (positive and v<0) for v in values):
        raise ValueError("Scales must be unique, nonzero and time scales positive")
    return tuple(sorted(values))

def parse(request):
    if not isinstance(request,dict) or set(request)!={"source","target","coordinate_scales","time_scales"}:
        raise ValueError("Invalid analogy request")
    source=system(request["source"]);target=system(request["target"])
    if len(source[0])!=len(target[0]):raise ValueError("Systems must have equal dimension")
    return source,target,options(request["coordinate_scales"]),options(request["time_scales"],positive=True)

def transform(field,perm,scales,time_scale):
    # y_i = s_i*x_perm[i], tau = k*t.
    # G_i(y) = s_i/k * F_perm[i](x), x_perm[j] = y_j/s_j.
    return tuple(tuple(sorted((tuple(p[j] for j in perm),
                              c*scales[i]/time_scale/prod(s**p[j] for s,j in zip(scales,perm)))
                              for p,c in field[source_index]))
                 for i,source_index in enumerate(perm))

def forward_check(source,target,perm,scales,time_scale):
    # Separate coefficient check in source coordinates:
    # k*G_i(SP*x) = s_i*F_perm[i](x).
    n=len(perm)
    for i,p in enumerate(target):
        actual={}
        for powers,c in p:
            original=[0]*n
            for j,index in enumerate(perm):original[index]=powers[j]
            actual[tuple(original)]=c*time_scale*prod(s**k for s,k in zip(scales,powers))
        expected={powers:c*scales[i] for powers,c in source[perm[i]]}
        if actual!=expected:return False
    return True

def mapping_record(perm,scales,k,source_box,source_initial,target_box,target_initial):
    mapped_box=tuple(tuple(sorted((scales[i]*source_box[j][0],scales[i]*source_box[j][1])))
                     for i,j in enumerate(perm))
    mapped_initial=tuple(scales[i]*source_initial[j] for i,j in enumerate(perm))
    return {"target_coordinate_source_indices":list(perm),"coordinate_scales":[str(s) for s in scales],
            "time_scale":str(k),"transformed_domain":[[str(v) for v in span] for span in mapped_box],
            "transformed_initial":[str(v) for v in mapped_initial],
            "domain_matches":mapped_box==target_box,"initial_matches":mapped_initial==target_initial,
            "coefficient_identity_verified":True,"forward_coefficient_check":True}

def explore(request):
    (source_box,source_initial,source),(target_box,target_initial,target),scales,times=parse(request)
    n=len(source);examined=identities=compatible=0
    examples=[];compatible_examples=[]
    for perm in permutations(range(n)):
        for s in product(scales,repeat=n):
            for k in times:
                examined+=1
                if examined>MAX_MAPPINGS:raise RuntimeError("Mapping budget exceeded")
                if transform(source,perm,s,k)!=target:continue
                if not forward_check(source,target,perm,s,k):raise RuntimeError("Forward coefficient check failed")
                identities+=1
                record=mapping_record(perm,s,k,source_box,source_initial,target_box,target_initial)
                if len(examples)<MAX_EXAMPLES:examples.append(record)
                if record["domain_matches"] and record["initial_matches"]:
                    compatible+=1
                    if len(compatible_examples)<MAX_EXAMPLES:compatible_examples.append(record)
    status=("compatible_structural_mapping" if compatible else
            "field_identity_without_matching_context" if identities else "no_mapping_in_declared_family")
    report={"protocol":VERSION,"request":request,"request_sha256":checksum(request),
            "status":status,"search":{"examined_mappings":examined,"maximum_mappings":MAX_MAPPINGS,
                      "exhaustive_on_declared_family":True,"field_identity_count":identities,
                      "context_compatible_count":compatible},
            "selected_mapping":compatible_examples[0] if compatible else None,
            "field_identity_examples":examples,"context_compatible_examples":compatible_examples,
            "unique_context_mapping":compatible==1,
            "mathematical_field_equivalence_found":identities>0,
            "declared_domain_and_initial_mapping_found":compatible>0,
            "physical_equivalence_verified":False,"independently_validated":False,
            "scientific_discovery_verified":False,"eligible_for_teaching_as_empirical_fact":False,
            "method_for_learner":["Normaliser les deux systèmes et déclarer les domaines et états initiaux.",
                                  "Énumérer des permutations et changements d'échelle inversibles des états et du temps.",
                                  "Appliquer la règle de dérivation et substituer les nouvelles coordonnées.",
                                  "Comparer exactement tous les coefficients du champ transformé puis contrôler l'identité dans les coordonnées de départ.",
                                  "Vérifier les domaines et conditions initiales, sans confondre une boîte déclarée avec une région invariante.",
                                  "Justifier séparément les unités, hypothèses, mesures et interprétations de chaque discipline."],
            "limitations":["One to four normalized variables; autonomous rational polynomial fields of degree <=3.",
                           "Search is exhaustive only for supplied scales and signed permutations, not general coordinate transformations.",
                           "Labels do not verify discipline, units or interpretation.",
                           "Matching boxes does not prove trajectories stay inside them or exist over a given horizon.",
                           "No physical equivalence, causal transfer, empirical validation or scientific novelty established."]}
    report["sha256"]=checksum(report)
    return report

def reproduce(report):
    if not isinstance(report,dict) or not {"request","sha256"}<=report.keys():raise ValueError("Invalid report")
    if checksum({k:v for k,v in report.items() if k!="sha256"})!=report["sha256"]:raise ValueError("Report checksum mismatch")
    other=explore(report["request"])
    return {"matches":other==report,"sha256":other["sha256"],"independent_verification":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("request",type=Path);p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    if args.request.stat().st_size>65536:p.error("Input exceeds 64 KiB")
    request=json.loads(args.request.read_text(encoding="utf-8"),object_pairs_hook=unique_object,parse_constant=reject_constant)
    report=explore(request)
    with args.output.open("x",encoding="utf-8") as f:json.dump(report,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(json.dumps({k:report[k] for k in ("status","search","selected_mapping","sha256")},indent=2))
    return 0

if __name__=="__main__":raise SystemExit(main())
