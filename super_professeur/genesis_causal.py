"""GENESIS V: exact binary back-door adjustment under a supplied causal DAG.

Graph assumptions are not inferred from data. Adjustment is a conditional
identification result, not empirical proof of causation.
"""
import argparse
from collections import defaultdict
from fractions import Fraction
from itertools import combinations
import json
from pathlib import Path
from .science import digest
from .sapiens_causal import name_ok

VERSION="genesis-backdoor-v1"
MAX_NODES=10
MAX_EDGES=24
MAX_MEASURED=7
MAX_TOTAL=1000000

def validate_graph(nodes,edges):
    if not isinstance(nodes,list) or not 2<=len(nodes)<=MAX_NODES or not all(name_ok(n) for n in nodes) or len(set(nodes))!=len(nodes):
        raise ValueError("Invalid graph nodes")
    if not isinstance(edges,list) or len(edges)>MAX_EDGES:raise ValueError("Invalid edge count")
    parents={n:set() for n in nodes}
    for edge in edges:
        if not isinstance(edge,list) or len(edge)!=2 or not all(isinstance(x,str) and x in parents for x in edge):
            raise ValueError("Invalid directed edge")
        a,b=edge
        if a==b or a in parents[b]:raise ValueError("Self-edge or duplicate edge")
        parents[b].add(a)
    pending=set(nodes)
    while pending:
        ready={n for n in pending if not parents[n]&pending}
        if not ready:raise ValueError("Cyclic causal graph")
        pending-=ready
    return parents

def ancestors(parents,nodes):
    found=set(nodes);pending=list(nodes)
    while pending:
        for parent in parents[pending.pop()]:
            if parent not in found:found.add(parent);pending.append(parent)
    return found

def descendants(parents,root):
    return {n for n in parents if n!=root and root in ancestors(parents,{n})}

def d_separated(parents,x,y,conditioned):
    # Ancestral moral graph criterion for d-separation in a DAG.
    conditioned=set(conditioned)
    relevant=ancestors(parents,{x,y}|conditioned)
    graph={n:set() for n in relevant}
    def connect(a,b):
        graph[a].add(b);graph[b].add(a)
    for child in relevant:
        incoming=sorted(parents[child]&relevant)
        for parent in incoming:connect(child,parent)
        for a,b in combinations(incoming,2):connect(a,b)
    visited=set(conditioned)|{x};pending=[x]
    while pending:
        current=pending.pop()
        if current==y:return False
        for node in graph[current]-visited:
            visited.add(node);pending.append(node)
    return True

def backdoor_sets(parents,treatment,outcome,measured):
    # Classical back-door criterion: no descendants of treatment, and
    # d-separation after deleting every outgoing treatment edge.
    forbidden=descendants(parents,treatment)
    eligible=sorted(set(measured)-{treatment,outcome}-forbidden)
    mutilated={n:p-{treatment} for n,p in parents.items()}
    valid=[];minimal=[]
    for size in range(len(eligible)+1):
        for values in combinations(eligible,size):
            if d_separated(mutilated,treatment,outcome,values):
                valid.append(values)
                if not any(set(old)<=set(values) for old in minimal):minimal.append(values)
    return {"eligible_covariates":eligible,
            "excluded_treatment_descendants":sorted(forbidden&set(measured)-{outcome}),
            "valid_sets":[list(v) for v in valid],"minimal_sets":[list(v) for v in minimal],
            "scope":"classical_backdoor_criterion_only"}

def parse(request):
    fields={"nodes","edges","measured","treatment","outcome","observations"}
    if not isinstance(request,dict) or set(request)!=fields:raise ValueError("Invalid causal request")
    parents=validate_graph(request["nodes"],request["edges"])
    measured=request["measured"]
    if not isinstance(measured,list) or not 2<=len(measured)<=MAX_MEASURED or not all(isinstance(n,str) and n in parents for n in measured) or len(set(measured))!=len(measured):
        raise ValueError("Invalid measured variables")
    treatment,outcome=request["treatment"],request["outcome"]
    if not isinstance(treatment,str) or not isinstance(outcome,str) or treatment==outcome or treatment not in measured or outcome not in measured:
        raise ValueError("Distinct measured treatment and outcome required")
    rows=request["observations"]
    if not isinstance(rows,list) or not 1<=len(rows)<=2**len(measured):raise ValueError("Invalid frequency table size")
    seen=set();total=0
    for row in rows:
        if not isinstance(row,dict) or set(row)!={"values","count"} or not isinstance(row["values"],dict) or set(row["values"])!=set(measured):
            raise ValueError("Each row must assign every measured variable")
        values=row["values"];count=row["count"]
        if any(type(v) is not bool for v in values.values()) or type(count) is not int or not 1<=count<=MAX_TOTAL:
            raise ValueError("Boolean assignments and positive integer counts required")
        signature=tuple(values[n] for n in sorted(measured))
        if signature in seen:raise ValueError("Duplicate frequency row")
        seen.add(signature);total+=count
    if total>MAX_TOTAL:raise ValueError("Frequency budget exceeded")
    return parents,measured,treatment,outcome,rows,total

def standardize(rows,treatment,outcome,covariates):
    strata=defaultdict(lambda:[[0,0],[0,0]])
    for row in rows:
        v=row["values"];count=row["count"]
        key=tuple(v[k] for k in covariates)
        arm=strata[key][int(v[treatment])]
        arm[0]+=count
        if v[outcome]:arm[1]+=count
    total=sum(a[0]+b[0] for a,b in strata.values())
    effects=[Fraction(0),Fraction(0)]
    records=[];missing=0
    for key,arms in sorted(strata.items()):
        weight=Fraction(sum(a[0] for a in arms),total)
        rates=[Fraction(success,n) if n else None for n,success in arms]
        if None in rates:missing+=1
        else:
            for i in range(2):effects[i]+=weight*rates[i]
        records.append({"values":dict(zip(covariates,key)),"weight":str(weight),
                        "control_count":arms[0][0],"treated_count":arms[1][0],
                        "control_outcome_rate":None if rates[0] is None else str(rates[0]),
                        "treated_outcome_rate":None if rates[1] is None else str(rates[1])})
    return {"covariates":list(covariates),"status":"positivity_failure" if missing else "computed",
            "unsupported_strata":missing,"strata":records,
            "control_risk":None if missing else str(effects[0]),
            "treated_risk":None if missing else str(effects[1]),
            "risk_difference":None if missing else str(effects[1]-effects[0])}

def analyze(request):
    parents,measured,treatment,outcome,rows,total=parse(request)
    graph=backdoor_sets(parents,treatment,outcome,measured)
    crude=standardize(rows,treatment,outcome,[])
    adjusted=[standardize(rows,treatment,outcome,z) for z in graph["minimal_sets"]]
    complete=[r for r in adjusted if r["status"]=="computed"]
    values={r["risk_difference"] for r in complete}
    status="not_identified_by_backdoor"
    if adjusted:
        if not complete:status="insufficient_overlap"
        elif len(values)>1:status="adjustment_estimates_disagree"
        elif len(complete)<len(adjusted):status="some_adjustments_lack_overlap"
        else:status="estimate_under_declared_assumptions"
    # Do not select a single estimate when competing valid adjustments disagree.
    estimate=next(iter(values)) if status=="estimate_under_declared_assumptions" else None
    report={"protocol":VERSION,"request":request,"request_sha256":digest(request),
            "status":status,"total_observations":total,
            "unmeasured_variables":sorted(set(parents)-set(measured)),
            "graph_analysis":graph,"crude_association":crude,
            "adjusted_estimates":adjusted,"conditional_risk_difference":estimate,
            "sign_reversal":None if estimate is None or crude["risk_difference"] is None else Fraction(estimate)*Fraction(crude["risk_difference"])<0,
            "assumptions":["Declared graph accurately represents causal structure, including relevant hidden common causes.",
                           "Consistency and no interference; treatment and outcome definitions are stable.",
                           "Observed frequency table represents the intended population; positivity within adjustment strata."],
            "method_for_learner":["Formuler les hypothèses causales avant d'examiner les résultats.",
                                  "Tracer les causes communes, médiateurs et colliders.",
                                  "Supprimer les flèches sortant du traitement et vérifier les chemins de confusion par d-séparation.",
                                  "Choisir les ensembles minimaux admissibles sans descendants du traitement.",
                                  "Comparer les risques dans chaque strate et pondérer par la fréquence de cette strate.",
                                  "Ne pas extrapoler dans une strate sans groupe témoin ou traité.",
                                  "Répliquer sur des données indépendantes et rechercher les biais non représentés dans le graphe."],
            "limitations":["Variables binaires, graphe acyclique déclaré, effet total sur la différence de risques.",
                           "Le critère back-door est suffisant mais non nécessaire; absence d'ensemble admissible ne prouve pas une impossibilité générale.",
                           "Fréquences empiriques exactes, pas d'intervalle de confiance, de test statistique ou de correction de biais de mesure.",
                           "L'accord entre estimations ne démontre pas la vérité du graphe."],
            "empirical_causality_verified":False,"scientific_discovery_verified":False,
            "independently_validated":False,"eligible_for_teaching_as_fact":False}
    report["sha256"]=digest(report)
    return report

def reproduce(report):
    if not isinstance(report,dict) or not {"request","sha256"}<=report.keys():raise ValueError("Invalid causal report")
    if digest({k:v for k,v in report.items() if k!="sha256"})!=report["sha256"]:
        raise ValueError("Report checksum mismatch")
    other=analyze(report["request"])
    return {"matches":other==report,"sha256":other["sha256"],"independent_verification":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("request",type=Path);p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    if args.request.stat().st_size>65536:p.error("Input exceeds 64 KiB")
    report=analyze(json.loads(args.request.read_text(encoding="utf-8")))
    with args.output.open("x",encoding="utf-8") as f:json.dump(report,f,ensure_ascii=False,indent=2)
    print(json.dumps({k:report[k] for k in ("status","graph_analysis","conditional_risk_difference","sign_reversal","sha256")},indent=2))
    return 0

if __name__=="__main__":raise SystemExit(main())
