"""SUPREME V: finite multicriteria decision analysis with interval uncertainty.

No implicit preference weights, probabilistic claims or physical validation.
All bounds, alternatives and priorities are declared by the caller.
"""
import argparse
from fractions import Fraction
import json
from pathlib import Path
from .genesis_discovery import bounded_number
from .genesis_certificates import checksum,unique_object,reject_constant
from .sapiens_causal import name_ok

VERSION="genesis-multicriteria-v1"
MAX_OPTIONS=32
MAX_CRITERIA=6

def interval(raw):
    if not isinstance(raw,list) or len(raw)!=2:
        raise ValueError("Expected closed interval")
    lo,hi=map(bounded_number,raw)
    if lo>hi:raise ValueError("Reversed interval")
    return lo,hi

def parse(request):
    if not isinstance(request,dict) or set(request)!={"criteria","options","weights"}:
        raise ValueError("Invalid decision request")
    raw=request["criteria"]
    if not isinstance(raw,list) or not 2<=len(raw)<=MAX_CRITERIA:
        raise ValueError("Use two to six criteria")
    criteria={}
    for c in raw:
        if not isinstance(c,dict) or set(c)!={"id","sense","scale","constraint"} or not name_ok(c["id"]) or c["id"] in criteria:
            raise ValueError("Invalid criterion")
        if c["sense"] not in ("minimize","maximize"):raise ValueError("Invalid objective sense")
        lo,hi=interval(c["scale"])
        if lo==hi:raise ValueError("Normalization requires a nonzero scale")
        constraint=c["constraint"]
        if constraint is not None:
            if not isinstance(constraint,dict) or set(constraint)!={"relation","value"} or constraint["relation"] not in ("ge","le"):
                raise ValueError("Invalid hard constraint")
            constraint=(constraint["relation"],bounded_number(constraint["value"]))
        criteria[c["id"]]=(c["sense"],lo,hi,constraint)
    raw=request["options"]
    if not isinstance(raw,list) or not 2<=len(raw)<=MAX_OPTIONS:
        raise ValueError("Use two to thirty-two options")
    options={}
    for o in raw:
        if not isinstance(o,dict) or set(o)!={"id","values"} or not name_ok(o["id"]) or o["id"] in options:
            raise ValueError("Invalid option")
        if not isinstance(o["values"],dict) or set(o["values"])!=set(criteria):
            raise ValueError("Supply every criterion")
        values={k:interval(v) for k,v in o["values"].items()}
        for k,(lo,hi) in values.items():
            _,a,b,_=criteria[k]
            if not a<=lo<=hi<=b:raise ValueError("Value outside declared normalization scale")
        options[o["id"]]=values
    raw=request["weights"]
    weights=None
    if raw is not None:
        if not isinstance(raw,dict) or set(raw)!=set(criteria):
            raise ValueError("Explicit weight per criterion required")
        weights={k:bounded_number(v) for k,v in raw.items()}
        if any(v<0 for v in weights.values()) or sum(weights.values())!=1:
            raise ValueError("Nonnegative weights must sum exactly to one")
    return criteria,options,weights

def constraint_status(span,constraint):
    if constraint is None:return "satisfied"
    lo,hi=span;relation,value=constraint
    if relation=="le":
        return "satisfied" if hi<=value else "violated" if lo>value else "uncertain"
    return "satisfied" if lo>=value else "violated" if hi<value else "uncertain"

def benefit(span,spec):
    lo,hi=span;sense,a,b,_=spec
    return ((lo-a)/(b-a),(hi-a)/(b-a)) if sense=="maximize" else ((b-hi)/(b-a),(b-lo)/(b-a))

def dominates(left,right,robust):
    if robust:
        pairs=[(left[k][0],right[k][1]) for k in left]
    else:
        pairs=[(sum(left[k])/2,sum(right[k])/2) for k in left]
    return all(a>=b for a,b in pairs) and any(a>b for a,b in pairs)

def analyze(request):
    criteria,options,weights=parse(request)
    records={};normalized={};scores={}
    for ident,values in sorted(options.items()):
        checks={k:constraint_status(values[k],criteria[k][3]) for k in sorted(criteria)}
        status="excluded" if "violated" in checks.values() else "uncertain" if "uncertain" in checks.values() else "admissible"
        normalized[ident]={k:benefit(values[k],criteria[k]) for k in sorted(criteria)}
        if weights is not None:
            scores[ident]=tuple(sum((weights[k]*normalized[ident][k][i] for k in criteria),Fraction(0)) for i in (0,1))
        records[ident]={"id":ident,"constraint_status":status,"constraint_checks":checks,
                        "normalized_benefit":{k:[str(v) for v in span] for k,span in normalized[ident].items()},
                        "weighted_score_interval":None if weights is None else [str(v) for v in scores[ident]]}
    admissible=[k for k,r in records.items() if r["constraint_status"]=="admissible"]
    uncertain=[k for k,r in records.items() if r["constraint_status"]=="uncertain"]
    excluded=[k for k,r in records.items() if r["constraint_status"]=="excluded"]
    def frontier(robust):
        edges=[(a,b) for a in admissible for b in admissible if a!=b and dominates(normalized[a],normalized[b],robust)]
        dominated={b for _,b in edges}
        return {"nondominated":[k for k in admissible if k not in dominated],
                "dominance_witnesses":[{"dominant":a,"dominated":b} for a,b in edges]}
    nominal=frontier(False);robust=frontier(True)
    # An uncertain alternative is not automatically rejected. A unique choice
    # must beat every other not-excluded option, even uncertain competitors.
    winner=None;status="no_certified_admissible_option"
    if admissible:
        if weights is None:status="tradeoffs_without_declared_weights"
        else:
            possible=admissible+uncertain
            strict=[a for a in admissible if all(scores[a][0]>scores[b][1] for b in possible if b!=a)]
            if len(strict)==1:winner=strict[0];status="unique_choice_under_declared_bounds_and_weights"
            else:status="weighted_choice_unresolved"
    report={"protocol":VERSION,"request":request,"request_sha256":checksum(request),
            "status":status,"admissible":admissible,"uncertain":uncertain,"excluded":excluded,
            "midpoint_pareto":nominal,"robust_pareto":robust,
            "selected_option":winner,"options":list(records.values()),
            "weights_declared":weights is not None,"physical_validation":False,
            "scientific_discovery_verified":False,"independently_validated":False,
            "eligible_for_teaching_as_empirical_fact":False,
            "method_for_learner":["Définir les critères, leurs sens, leurs échelles et les contraintes avant la comparaison.",
                                  "Consigner les bornes d'incertitude de chaque solution dans les unités appropriées.",
                                  "Distinguer contraintes garanties, impossibles et incertaines.",
                                  "Normaliser les bénéfices et comparer les fronts de Pareto sur les solutions admissibles.",
                                  "Déclarer les préférences explicitement avant de calculer un score pondéré.",
                                  "Ne sélectionner une solution unique que si sa borne inférieure dépasse les bornes supérieures des concurrentes non exclues.",
                                  "Réexaminer les mesures et les préférences avant une décision réelle."],
            "limitations":["Comparaison finie de solutions fournies; aucune recherche globale de nouvelles solutions.",
                           "Les échelles, contraintes, poids et intervalles sont déclarés, non vérifiés physiquement.",
                           "Le front aux milieux est descriptif; le front robuste n'est pas un ensemble de solutions toutes optimales.",
                           "Les intervalles ignorent les dépendances entre critères; leur agrégation est conservative.",
                           "Une option admissible n'est garantie que sous les bornes et contraintes déclarées."]}
    report["sha256"]=checksum(report)
    return report

def reproduce(report):
    if not isinstance(report,dict) or not {"request","sha256"}<=report.keys():raise ValueError("Invalid decision report")
    if checksum({k:v for k,v in report.items() if k!="sha256"})!=report["sha256"]:
        raise ValueError("Report checksum mismatch")
    result=analyze(report["request"])
    return {"matches":result==report,"sha256":result["sha256"],"independent_verification":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("request",type=Path);p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    if args.request.stat().st_size>65536:p.error("Input exceeds 64 KiB")
    request=json.loads(args.request.read_text(encoding="utf-8"),object_pairs_hook=unique_object,parse_constant=reject_constant)
    report=analyze(request)
    with args.output.open("x",encoding="utf-8") as f:json.dump(report,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(json.dumps({k:report[k] for k in ("status","admissible","uncertain","excluded","selected_option","sha256")},indent=2))
    return 0

if __name__=="__main__":raise SystemExit(main())
