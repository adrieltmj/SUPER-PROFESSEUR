"""GENESIS VIII: bounded exact polynomial optimization on closed rational boxes.

Branch and bound provides a conservative optimum bracket, not a claim of
physical feasibility. All objectives and constraints are structured data.
"""
import argparse
from fractions import Fraction
from itertools import product
import heapq
import json
from pathlib import Path
from .genesis_discovery import bounded_number
from .genesis_falsification import parse as parse_box, enclosure, interval_truth, truth, evaluate, box_json
from .science import digest

VERSION="genesis-optimization-v1"
MAX_BOXES=255
MAX_DEPTH=12
MAX_SEEDS=16

def parse(request):
    fields={"domain","constraints","objective","sense","tolerance","feasible_points"}
    if not isinstance(request,dict) or set(request)!=fields or request["sense"] not in ("minimize","maximize"):
        raise ValueError("Invalid optimization request")
    box,constraints,(_,objective)=parse_box({"domain":request["domain"],
        "assumptions":request["constraints"],"claim":{"relation":"eq","terms":request["objective"]}})
    tolerance=bounded_number(request["tolerance"])
    if tolerance<0:raise ValueError("Negative optimality tolerance")
    points=request["feasible_points"]
    if not isinstance(points,list) or len(points)>MAX_SEEDS:raise ValueError("At most sixteen feasible points")
    seeds=[]
    for raw in points:
        if not isinstance(raw,list) or len(raw)!=len(box):raise ValueError("Invalid feasible point")
        x=tuple(bounded_number(v) for v in raw)
        if not all(lo<=v<=hi for v,(lo,hi) in zip(x,box)) or not all(truth(r,evaluate(p,x)) for r,p in constraints):
            raise ValueError("Declared feasible point violates domain or constraints")
        if x in seeds:raise ValueError("Duplicate feasible point")
        seeds.append(x)
    sign=1 if request["sense"]=="minimize" else -1
    return box,constraints,tuple((p,sign*c) for p,c in objective),sign,tolerance,seeds

def optimize(request):
    domain,constraints,objective,sign,tolerance,seeds=parse(request)
    best=None;best_point=None;visited=0;tested=0
    heap=[];terminal=[];closed=[]
    def sample(point):
        nonlocal best,best_point,tested
        tested+=1
        if not all(truth(r,evaluate(p,point)) for r,p in constraints):return
        value=evaluate(objective,point)
        if best is None or (value,point)<(best,best_point):
            best,best_point=value,point
    for point in seeds:sample(point)
    def inspect(box,depth):
        nonlocal visited
        visited+=1
        if visited>MAX_BOXES:raise RuntimeError("Box budget exceeded")
        bounds=[enclosure(p,box) for _,p in constraints]
        lower,upper=enclosure(objective,box)
        leaf={"box":box_json(box),"objective_bounds_transformed":[str(lower),str(upper)],
              "constraint_bounds":[[str(a),str(b)] for a,b in bounds]}
        if any(interval_truth(r,s) is False for (r,_),s in zip(constraints,bounds)):
            closed.append({**leaf,"classification":"infeasible_interval"})
            return
        mid=tuple((lo+hi)/2 for lo,hi in box)
        for point in dict.fromkeys([mid,*product(*[(lo,hi) for lo,hi in box])]):sample(point)
        if best is not None and lower>=best:
            closed.append({**leaf,"classification":"cannot_improve_incumbent"})
        elif depth>=MAX_DEPTH or all(lo==hi for lo,hi in box):
            terminal.append((lower,leaf))
        else:
            heapq.heappush(heap,(lower,visited,depth,box,leaf))
    def lower_bound():
        values=[v for v,_ in terminal]
        if heap:values.append(heap[0][0])
        if best is not None:values.append(best)
        return min(values) if values else None
    inspect(domain,0)
    while heap and visited+2<=MAX_BOXES:
        lower=lower_bound()
        if best is not None and best-lower<=tolerance:break
        lb,_,depth,box,leaf=heapq.heappop(heap)
        if best is not None and lb>=best:
            closed.append({**leaf,"classification":"cannot_improve_incumbent"})
            continue
        axis=max(range(len(box)),key=lambda i:box[i][1]-box[i][0])
        lo,hi=box[axis];mid=(lo+hi)/2
        left=list(box);right=list(box)
        left[axis]=(lo,mid);right[axis]=(mid,hi)
        inspect(tuple(left),depth+1);inspect(tuple(right),depth+1)
    lower=lower_bound()
    if best is None:
        status="infeasible_on_declared_domain" if lower is None else "no_feasible_witness"
        gap=None
    else:
        gap=best-lower
        if gap<0:raise RuntimeError("Invalid optimum bracket")
        status="exact_optimum_certified" if gap==0 else "tolerance_certified" if gap<=tolerance else "bounded_approximation"
    def s(v):return None if v is None else str(v)
    if best is not None:
        if not all(lo<=v<=hi for v,(lo,hi) in zip(best_point,domain)) or not all(truth(r,evaluate(p,best_point)) for r,p in constraints) or evaluate(objective,best_point)!=best:
            raise RuntimeError("Incumbent verification failed")
    leaves=closed+[{**leaf,"classification":"open_bound"} for _,_,_,_,leaf in heap]+[{**leaf,"classification":"depth_or_width_limit"} for _,leaf in terminal]
    report={"protocol":VERSION,"request":request,"request_sha256":digest(request),
            "status":status,"sense":request["sense"],
            "best_feasible_point":None if best_point is None else [str(v) for v in best_point],
            "best_feasible_objective":None if best is None else str(sign*best),
            "optimum_bounds":{"lower":s(lower if sign==1 else None if best is None else -best),
                              "upper":s(best if sign==1 else None if lower is None else -lower)},
            "absolute_optimality_gap":s(gap),
            "search":{"visited_boxes":visited,"tested_points":tested,"maximum_boxes":MAX_BOXES,"maximum_depth":MAX_DEPTH,
                      "partition_leaves":len(leaves),"open_leaves":len(heap)+len(terminal),
                      "infeasible_leaves":sum(l["classification"]=="infeasible_interval" for l in leaves)},
            "certificate_leaves":leaves,"certificate_objective_sign":sign,
            "mathematical_optimum_certified":status=="exact_optimum_certified",
            "within_declared_optimality_tolerance":status in ("exact_optimum_certified","tolerance_certified"),
            "physical_feasibility_verified":False,"scientific_discovery_verified":False,
            "independently_validated":False,"eligible_for_teaching_as_empirical_fact":False,
            "method_for_learner":["Définir la fonction objectif, le domaine, les contraintes et la tolérance avant le calcul.",
                                  "Vérifier chaque point candidat par substitution rationnelle exacte.",
                                  "Encadrer la fonction objectif et les contraintes sur chaque boîte.",
                                  "Écarter les boîtes impossibles ou incapables d'améliorer la solution réalisable.",
                                  "Subdiviser les autres boîtes et comparer la meilleure valeur réalisable à la borne globale.",
                                  "Arrêter avec un certificat exact, une tolérance démontrée ou une approximation bornée.",
                                  "Vérifier indépendamment les contraintes et la faisabilité réelle avant une application scientifique."],
            "limitations":["Polynômes rationnels de degré total quatre au plus, une à quatre variables et quatre contraintes.",
                           "La recherche est limitée à 255 boîtes; une solution réalisable peut rester non trouvée.",
                           "Les bornes sont conservatrices et peuvent être larges.",
                           "Les contraintes et unités sont déclarées; aucune validation physique ou nouveauté scientifique."]}
    report["sha256"]=digest(report)
    return report

def reproduce(report):
    if not isinstance(report,dict) or not {"request","sha256"}<=report.keys():raise ValueError("Invalid report")
    if digest({k:v for k,v in report.items() if k!="sha256"})!=report["sha256"]:
        raise ValueError("Report checksum mismatch")
    result=optimize(report["request"])
    return {"matches":result==report,"sha256":result["sha256"],"independent_verification":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("request",type=Path);p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    if args.request.stat().st_size>65536:p.error("Input exceeds 64 KiB")
    result=optimize(json.loads(args.request.read_text(encoding="utf-8")))
    with args.output.open("x",encoding="utf-8") as f:json.dump(result,f,ensure_ascii=False,indent=2)
    print(json.dumps({k:result[k] for k in ("status","best_feasible_point","optimum_bounds","absolute_optimality_gap","sha256")},indent=2))
    return 0

if __name__=="__main__":raise SystemExit(main())
