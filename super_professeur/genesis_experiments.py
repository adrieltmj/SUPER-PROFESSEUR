"""GENESIS VII: finite experimental design with bounded uncertainty and cost.

Compare supplied polynomial hypotheses, not their truth or probability. Search
only the user-approved candidate measurement settings; never execute experiments.
"""
import argparse
from fractions import Fraction
from itertools import combinations
import json
from pathlib import Path
from .genesis_discovery import bounded_number
from .genesis_falsification import parse_relation,evaluate
from .science import digest
from .sapiens_causal import name_ok

VERSION="genesis-experiment-design-v1"
MAX_CANDIDATES=16
MAX_MEASUREMENTS=4
MAX_PLANS=2517

def nonnegative(value):
    v=bounded_number(value)
    if v<0:raise ValueError("Uncertainty must be nonnegative")
    return v

def parse(request):
    if not isinstance(request,dict) or set(request)!={"variables","hypotheses","candidates","budget","max_measurements"}:
        raise ValueError("Invalid experimental design request")
    n,budget,limit=(request[k] for k in ("variables","budget","max_measurements"))
    if type(n) is not int or not 1<=n<=4 or type(budget) is not int or not 1<=budget<=1000000 or type(limit) is not int or not 1<=limit<=MAX_MEASUREMENTS:
        raise ValueError("Variable, cost or measurement budget outside bounds")
    raw=request["hypotheses"]
    if not isinstance(raw,list) or not 2<=len(raw)<=5:raise ValueError("Supply two to five hypotheses")
    hypotheses={}
    for h in raw:
        if not isinstance(h,dict) or set(h)!={"id","terms","uncertainty"} or not name_ok(h["id"]) or h["id"] in hypotheses:
            raise ValueError("Invalid or duplicate hypothesis ID")
        _,poly=parse_relation({"relation":"eq","terms":h["terms"]},n)
        hypotheses[h["id"]]=(poly,nonnegative(h["uncertainty"]))
    raw=request["candidates"]
    if not isinstance(raw,list) or not 1<=len(raw)<=MAX_CANDIDATES:
        raise ValueError("Supply one to sixteen candidate measurements")
    candidates={};points=set()
    for c in raw:
        if not isinstance(c,dict) or set(c)!={"id","x","measurement_error","cost"} or not name_ok(c["id"]) or c["id"] in candidates:
            raise ValueError("Invalid or duplicate candidate ID")
        if not isinstance(c["x"],list) or len(c["x"])!=n or type(c["cost"]) is not int or not 1<=c["cost"]<=1000000:
            raise ValueError("Invalid setting or cost")
        point=tuple(bounded_number(v) for v in c["x"])
        if point in points:raise ValueError("Repeated measurement setting")
        points.add(point)
        candidates[c["id"]]=(point,nonnegative(c["measurement_error"]),c["cost"])
    return hypotheses,candidates,budget,limit

def separation(a,b):
    # Strict positive gap: touching closed intervals are NOT distinguishable.
    return max(Fraction(0),a[0]-b[1],b[0]-a[1])

def design(request):
    hypotheses,candidates,budget,limit=parse(request)
    pairs=list(combinations(sorted(hypotheses),2))
    records={};coverage={}
    for ident,(point,error,cost) in sorted(candidates.items()):
        intervals={};predictions={}
        for h,(poly,uncertainty) in sorted(hypotheses.items()):
            center=evaluate(poly,point)
            radius=uncertainty+error
            intervals[h]=(center-radius,center+radius)
            predictions[h]={"center":str(center),"possible_measurement":[str(v) for v in intervals[h]]}
        gaps={p:separation(intervals[p[0]],intervals[p[1]]) for p in pairs}
        coverage[ident]={p for p,v in gaps.items() if v>0}
        records[ident]={"id":ident,"x":[str(v) for v in point],"cost":cost,"measurement_error":str(error),
                        "predictions":predictions,
                        "distinguished_pairs":[list(p) for p in pairs if p in coverage[ident]],
                        "pair_gaps":[{"pair":list(p),"gap":str(gaps[p])} for p in pairs]}
    best=();best_key=(0,0,0,());covered=set();examined=1;affordable=1
    # Lexicographic objective: maximum pair coverage, minimum cost, then
    # fewer measurements and stable ID tie-break. Empty plan is a valid abstention.
    for size in range(1,min(limit,len(candidates))+1):
        for plan in combinations(sorted(candidates),size):
            examined+=1
            if examined>MAX_PLANS:raise RuntimeError("Plan search budget exceeded")
            cost=sum(candidates[i][2] for i in plan)
            if cost>budget:continue
            affordable+=1
            union=set().union(*(coverage[i] for i in plan))
            key=(-len(union),cost,len(plan),plan)
            if key<best_key:
                best,best_key,covered=plan,key,union
    available=set().union(*(coverage[i] for i in candidates))
    status="no_discriminating_plan" if not covered else "all_pairs_distinguished" if len(covered)==len(pairs) else "partially_distinguishing_plan"
    report={"protocol":VERSION,"request":request,"request_sha256":digest(request),"status":status,
            "selected_measurements":list(best),"total_cost":sum(candidates[i][2] for i in best),"budget":budget,
            "pair_count":len(pairs),"distinguished_pairs":[list(p) for p in pairs if p in covered],
            "unresolved_pairs":[list(p) for p in pairs if p not in covered],
            "indistinguishable_on_candidate_grid":[list(p) for p in pairs if p not in available],
            "candidates":[records[i] for i in sorted(records)],
            "search":{"plans_examined":examined,"affordable_plans":affordable,"exhaustive_on_declared_grid":True,
                      "objective":"maximum pair coverage, minimum cost, minimum number of measurements, lexical IDs",
                      "maximum_plans":MAX_PLANS},
            "method_for_learner":["Déclarer les hypothèses concurrentes et les réglages réalisables avant les mesures.",
                                  "Préciser les bornes d'incertitude des modèles et des instruments, dans la même unité de sortie.",
                                  "Calculer pour chaque hypothèse l'intervalle des observations possibles.",
                                  "Retenir une séparation seulement si deux intervalles fermés sont strictement disjoints.",
                                  "Choisir un ensemble de mesures qui distingue le plus de paires sous le budget.",
                                  "Consigner le plan avant les mesures, puis confronter les résultats à toutes les hypothèses.",
                                  "Réviser les hypothèses et reproduire les résultats indépendamment."],
            "limitations":["Modèles polynomiaux normalisés, bornes d'erreur déterministes déclarées et coûts abstraits.",
                           "Les intervalles supposent les bornes d'incertitude valides; aucune probabilité de succès n'est calculée.",
                           "L'optimalité est limitée à la liste finie de réglages fournie.",
                           "Aucune faisabilité physique, sûreté, causalité ou nouveauté scientifique n'est établie."],
            "experiment_executed":False,"physical_feasibility_verified":False,
            "empirical_validation":False,"scientific_discovery_verified":False,
            "independently_validated":False,"eligible_for_teaching_as_fact":False}
    report["sha256"]=digest(report)
    return report

def reproduce(report):
    if not isinstance(report,dict) or not {"request","sha256"}<=report.keys():
        raise ValueError("Invalid report")
    if digest({k:v for k,v in report.items() if k!="sha256"})!=report["sha256"]:
        raise ValueError("Report checksum mismatch")
    other=design(report["request"])
    return {"matches":other==report,"sha256":other["sha256"],"independent_verification":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("request",type=Path);p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    if args.request.stat().st_size>65536:p.error("Input exceeds 64 KiB")
    report=design(json.loads(args.request.read_text(encoding="utf-8")))
    with args.output.open("x",encoding="utf-8") as f:json.dump(report,f,ensure_ascii=False,indent=2)
    print(json.dumps({k:report[k] for k in ("status","selected_measurements","total_cost","distinguished_pairs","unresolved_pairs","sha256")},indent=2))
    return 0

if __name__=="__main__":raise SystemExit(main())
