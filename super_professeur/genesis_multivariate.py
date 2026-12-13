"""GENESIS III: bounded multivariate sparse regression with exact rational fitting.

No arbitrary expressions or physical claims. Larger searches are heuristic;
validation selects among fitted hypotheses and test labels never guide search.
"""
import argparse
from fractions import Fraction
from itertools import combinations,product
from math import comb
import json
from pathlib import Path
from .genesis_discovery import PARTS,basis,fit,mse,predict,serialized,model_key
from .math_tools import rational
from .science import digest

VERSION="genesis-multivariate-v1"
MAX_ATTEMPTS=512
BEAM_WIDTH=4
MAX_POINTS=40

def number(value):
    x=rational(value)
    if abs(x.numerator)>10000 or x.denominator>1000:
        raise ValueError("Normalized rational outside resource bounds")
    return x

def parse(request):
    if not isinstance(request,dict) or set(request)!={"variables","degree","max_terms","tolerance","observations"}:
        raise ValueError("Invalid multivariate request")
    n,degree,terms=(request[k] for k in ("variables","degree","max_terms"))
    if type(n) is not int or not 3<=n<=4 or type(degree) is not int or not 1<=degree<=3 or type(terms) is not int or not 1<=terms<=4:
        raise ValueError("Use 3-4 normalized variables, degree 1-3, 1-4 terms")
    tolerance=number(request["tolerance"])
    if tolerance<0:raise ValueError("Negative tolerance")
    groups=request["observations"]
    if not isinstance(groups,dict) or set(groups)!=set(PARTS):
        raise ValueError("Separate training, validation and test required")
    seen=set();parsed={}
    for part in PARTS:
        rows=groups[part]
        if not isinstance(rows,list) or not (8 if part=="train" else 3)<=len(rows)<=MAX_POINTS:
            raise ValueError("Observation count outside bounds")
        parsed[part]=[]
        for row in rows:
            if not isinstance(row,dict) or set(row)!={"x","y"} or not isinstance(row["x"],list) or len(row["x"])!=n:
                raise ValueError("Invalid observation")
            x=tuple(number(v) for v in row["x"]);y=number(row["y"])
            if x in seen:raise ValueError("Repeated input across or within partitions")
            seen.add(x);parsed[part].append((x,y))
    if len(seen)>MAX_POINTS:raise ValueError("Total observation budget exceeded")
    return n,degree,terms,tolerance,parsed

def search(train,validation,n,degree,terms,*,allowed_powers=None):
    powers=basis(n,degree)
    if allowed_powers is not None:
        allowed=set(allowed_powers)
        if not allowed<=set(powers):raise ValueError("Invalid restricted basis")
        powers=[p for p in powers if p in allowed]
    total=sum(comb(len(powers),k) for k in range(1,terms+1))
    attempted=set();singular=0;models={}
    def evaluate(support):
        nonlocal singular
        if support in attempted:raise RuntimeError("Duplicate support search")
        if len(attempted)>=MAX_ATTEMPTS:raise RuntimeError("Search budget exceeded")
        attempted.add(support)
        model=fit(tuple(powers[i] for i in support),train)
        if model is None:
            singular+=1;return None
        if model not in models:models[model]=(mse(model,train),mse(model,validation))
        return (models[model][0],model_key(model),support)
    exhaustive=total<=MAX_ATTEMPTS
    if exhaustive:
        for size in range(1,terms+1):
            for support in combinations(range(len(powers)),size):evaluate(support)
    else:
        frontier=[(i,) for i in range(len(powers))]
        for size in range(1,terms+1):
            results=[]
            for support in frontier:
                entry=evaluate(support)
                if entry is not None:results.append(entry)
            # The expansion order depends only on training error, never validation/test.
            beam=sorted(results)[:BEAM_WIDTH]
            frontier=sorted({tuple(sorted((*s,i))) for _,_,s in beam for i in range(len(powers)) if i not in s})
            if not frontier:break
    if not models and allowed_powers is None:raise RuntimeError("No identifiable candidate")
    ranked=sorted(models,key=lambda m:(models[m][1],model_key(m),models[m][0]))
    stats={"strategy":"exhaustive" if exhaustive else "training_error_beam",
           "exhaustive":exhaustive,"beam_width":None if exhaustive else BEAM_WIDTH,
           "basis_terms":len(powers),"possible_supports":total,"attempted_supports":len(attempted),
           "singular_supports":singular,"unique_models":len(models),"maximum_attempts":MAX_ATTEMPTS,
           "unexamined_supports":total-len(attempted)}
    return ranked,models,stats

def next_measurement(best,other,groups):
    development=groups["train"]+groups["validation"]
    n=len(development[0][0])
    axes=[]
    for j in range(n):
        lo=min(x[j] for x,_ in development);hi=max(x[j] for x,_ in development)
        axes.append(sorted({lo,(lo+hi)/2,hi}))
    known={x for part in PARTS for x,_ in groups[part]}
    available=[x for x in product(*axes) if x not in known]
    if not available:return None
    point=max(available,key=lambda x:(abs(predict(best,x)-predict(other,x)),x))
    p,q=predict(best,point),predict(other,point)
    if p==q:return None
    return {"x":[str(v) for v in point],"selected_prediction":str(p),"alternative_prediction":str(q),
            "absolute_difference":str(abs(p-q)),"grid_candidates":len(available),
            "requires_new_measurement":True,"physical_feasibility_verified":False}

def discover(request):
    n,degree,terms,tolerance,groups=parse(request)
    ranked,metrics,stats=search(groups["train"],groups["validation"],n,degree,terms)
    best=ranked[0]
    train_error,val_error=metrics[best]
    # Final hypothesis selected before accessing any reserved test responses.
    test_error=mse(best,groups["test"])
    errors={"train":train_error,"validation":val_error,"test":test_error}
    supported=all(e<=tolerance*tolerance for e in errors.values())
    ties=sum(metrics[m][1]==val_error for m in ranked[1:])
    alternative=ranked[1] if len(ranked)>1 else None
    status="candidate_not_supported"
    if supported:status="ambiguous_candidates" if ties else "candidate_supported_on_supplied_data"
    constant=((tuple(0 for _ in range(n)),sum((y for _,y in groups["train"]),Fraction(0))/len(groups["train"])),)
    report={"protocol":VERSION,"request":request,"request_sha256":digest(request),
            "status":status,"selected_model":serialized(best),
            "within_preregistered_rmse_tolerance":supported,
            "mse":{k:str(v) for k,v in errors.items()},
            "constant_baseline_mse":{k:str(mse(constant,v)) for k,v in groups.items()},
            "search":{**stats,"equal_validation_alternatives":ties},
            "alternative":None if alternative is None else {"model":serialized(alternative),"validation_mse":str(metrics[alternative][1])},
            "proposed_experiment":None if alternative is None else next_measurement(best,alternative,groups),
            "test_predictions":[{"x":[str(v) for v in x],"observed":str(y),"predicted":str(predict(best,x)),
                                 "residual":str(y-predict(best,x))} for x,y in groups["test"]],
            "method_for_learner":["Normaliser et documenter les grandeurs; réserver les mesures de test.",
                                  "Construire les monômes et interactions jusqu'au degré autorisé.",
                                  "Ajuster chaque support par moindres carrés exacts; écarter les systèmes singuliers.",
                                  "Si la recherche est heuristique, développer les supports les mieux ajustés sur l'apprentissage seulement.",
                                  "Sélectionner avec la validation puis calculer une seule fois l'erreur de test du modèle choisi.",
                                  "Comparer au modèle constant, reproduire les calculs et effectuer une nouvelle mesure discriminante."],
            "limitations":["Trois ou quatre variables normalisées; pas de contrôle dimensionnel automatique dans ce protocole.",
                           "Les modèles non explorés peuvent être meilleurs; absence de garantie d'optimalité globale en mode faisceau.",
                           "Les données et la tolérance sont déclarées, non certifiées indépendamment.",
                           "Une relation ajustée n'établit ni causalité, ni validité physique, ni nouveauté."],
            "scientific_discovery_verified":False,"physical_validation":False,
            "independently_validated":False,"eligible_for_teaching_as_fact":False}
    report["sha256"]=digest(report)
    return report

def reproduce(report):
    if not isinstance(report,dict) or not {"request","sha256"}<=report.keys():
        raise ValueError("Invalid report")
    if digest({k:v for k,v in report.items() if k!="sha256"})!=report["sha256"]:
        raise ValueError("Report checksum mismatch")
    result=discover(report["request"])
    return {"matches":result==report,"sha256":result["sha256"],"independent_verification":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("request",type=Path);p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    if args.request.stat().st_size>65536:p.error("Input exceeds 64 KiB")
    result=discover(json.loads(args.request.read_text(encoding="utf-8")))
    with args.output.open("x",encoding="utf-8") as f:json.dump(result,f,ensure_ascii=False,indent=2)
    print(json.dumps({k:result[k] for k in ("status","mse","search","selected_model","sha256")},indent=2))
    return 0

if __name__=="__main__":raise SystemExit(main())
