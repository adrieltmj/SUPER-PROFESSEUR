"""GENESIS I: bounded sparse polynomial induction from dimensionless observations.

Exact rational arithmetic; no arbitrary code, physical claims or automatic publication.
Fit on training data, rank on validation data, test the selected model once.
"""
import argparse
from fractions import Fraction
from itertools import combinations,product
import json
from pathlib import Path
from .math_tools import rational
from .science import digest

VERSION="genesis-sparse-polynomial-v1"
PARTS=("train","validation","test")
MAX_POINTS=36
MAX_CANDIDATES=175

def bounded_number(value):
    x=rational(value)
    if abs(x.numerator)>10**6 or x.denominator>10**6:
        raise ValueError("Input rational exceeds laboratory bounds")
    return x

def parse(request):
    if not isinstance(request,dict) or set(request)!={"variables","degree","max_terms","tolerance","observations"}:
        raise ValueError("Invalid discovery request")
    n,degree,terms=(request[k] for k in ("variables","degree","max_terms"))
    if type(n) is not int or not 1<=n<=2 or type(degree) is not int or not 1<=degree<=3 or type(terms) is not int or not 1<=terms<=3:
        raise ValueError("Supported: 1-2 dimensionless variables, degree 1-3, 1-3 terms")
    tolerance=bounded_number(request["tolerance"])
    if tolerance<0:raise ValueError("Tolerance must be nonnegative")
    groups=request["observations"]
    if not isinstance(groups,dict) or set(groups)!=set(PARTS):
        raise ValueError("Separate train, validation and test observations required")
    parsed={};seen=set()
    for name in PARTS:
        rows=groups[name]
        minimum=5 if name=="train" else 2
        if not isinstance(rows,list) or not minimum<=len(rows)<=MAX_POINTS:
            raise ValueError("Insufficient or excessive observations")
        parsed[name]=[]
        for row in rows:
            if not isinstance(row,dict) or set(row)!={"x","y"} or not isinstance(row["x"],list) or len(row["x"])!=n:
                raise ValueError("Invalid observation")
            x=tuple(bounded_number(v) for v in row["x"])
            y=bounded_number(row["y"])
            if x in seen:raise ValueError("Repeated inputs across or within splits")
            seen.add(x);parsed[name].append((x,y))
    if len(seen)>MAX_POINTS:raise ValueError("Total observation budget exceeded")
    return n,degree,terms,tolerance,parsed

def basis(n,degree):
    return sorted((p for p in product(range(degree+1),repeat=n) if sum(p)<=degree),key=lambda p:(sum(p),p))

def monomial(x,powers):
    out=Fraction(1)
    for v,p in zip(x,powers):out*=v**p
    return out

def solve(matrix,rhs):
    """Gauss-Jordan elimination; return None for singular designs."""
    n=len(rhs)
    a=[list(row)+[value] for row,value in zip(matrix,rhs)]
    for i in range(n):
        pivot=next((j for j in range(i,n) if a[j][i]),None)
        if pivot is None:return None
        a[i],a[pivot]=a[pivot],a[i]
        value=a[i][i];a[i]=[x/value for x in a[i]]
        for j in range(n):
            if j==i:continue
            factor=a[j][i]
            if factor:a[j]=[u-factor*v for u,v in zip(a[j],a[i])]
    return tuple(row[-1] for row in a)

def predict(model,x):
    return sum((c*monomial(x,p) for p,c in model),Fraction(0))

def mse(model,rows):
    return sum(((predict(model,x)-y)**2 for x,y in rows),Fraction(0))/len(rows)

def fit(powers,rows):
    design=[[monomial(x,p) for p in powers] for x,_ in rows]
    n=len(powers)
    gram=[[sum((row[i]*row[j] for row in design),Fraction(0)) for j in range(n)] for i in range(n)]
    rhs=[sum((row[i]*obs[1] for row,obs in zip(design,rows)),Fraction(0)) for i in range(n)]
    coeff=solve(gram,rhs)
    if coeff is None:return None
    model=tuple((p,c) for p,c in zip(powers,coeff) if c) or ((tuple(0 for _ in powers[0]),Fraction(0)),)
    # Independent normal-equation residual check using original observations.
    for p in powers:
        if sum((monomial(x,p)*(predict(model,x)-y) for x,y in rows),Fraction(0)):
            raise RuntimeError("Least squares stationarity check failed")
    return model

def serialized(model):
    return [{"powers":list(p),"coefficient":str(c)} for p,c in model]

def model_key(model):
    return (len(model),max(sum(p) for p,_ in model),tuple((p,str(c)) for p,c in model))

def fit_candidates(train,validation,n,degree,max_terms,*,allowed_powers=None):
    candidates={};attempted=singular=0
    powers_list=basis(n,degree)
    if allowed_powers is not None:
        allowed=set(allowed_powers)
        if not allowed<=set(powers_list):raise ValueError("Invalid restricted basis")
        powers_list=[p for p in powers_list if p in allowed]
    for size in range(1,max_terms+1):
        for powers in combinations(powers_list,size):
            attempted+=1
            if attempted>MAX_CANDIDATES:raise RuntimeError("Search budget exceeded")
            model=fit(powers,train)
            if model is None:
                singular+=1;continue
            if model not in candidates:
                candidates[model]=(mse(model,validation),mse(model,train))
    if not candidates and allowed_powers is None:raise RuntimeError("No candidate models")
    ranked=sorted(candidates,key=lambda m:(candidates[m][0],model_key(m),candidates[m][1]))
    return ranked,candidates,attempted,singular

def discriminating_point(best,alternative,development):
    # Proposed experiment depends on train/validation only, never the test labels.
    n=len(development[0][0])
    axes=[]
    for i in range(n):
        lo=min(x[i] for x,_ in development);hi=max(x[i] for x,_ in development)
        axes.append(sorted({lo+(hi-lo)*Fraction(k,8) for k in range(9)}))
    existing={x for x,_ in development}
    points=[x for x in product(*axes) if x not in existing]
    if not points:return None
    x=max(points,key=lambda x:(abs(predict(best,x)-predict(alternative,x)),x))
    p,q=predict(best,x),predict(alternative,x)
    if p==q:return None
    return {"x":[str(v) for v in x],"selected_prediction":str(p),"alternative_prediction":str(q),
            "absolute_difference":str(abs(p-q)),"scope":"within_coordinate_bounds_of_development_data",
            "requires_new_measurement":True}

def discover(request):
    n,degree,max_terms,tolerance,groups=parse(request)
    train,validation,test=(groups[k] for k in PARTS)
    ranked,metrics,attempted,singular=fit_candidates(train,validation,n,degree,max_terms)
    best=ranked[0];val_error,train_error=metrics[best]
    # Selection is complete before evaluating the reserved test responses.
    test_error=mse(best,test)
    constant=((tuple(0 for _ in range(n)),sum((y for _,y in train),Fraction(0))/len(train)),)
    baseline={name:str(mse(constant,groups[name])) for name in PARTS}
    alternatives=[m for m in ranked[1:] if metrics[m][0]==val_error]
    alternative=ranked[1] if len(ranked)>1 else None
    supported=all(e<=tolerance*tolerance for e in (train_error,val_error,test_error))
    status="candidate_supported_on_supplied_data" if supported else "candidate_not_supported"
    if supported and alternatives:status="ambiguous_candidates"
    experiment=discriminating_point(best,alternative,train+validation) if alternative else None
    if experiment:
        # A point already held out by the user is not a genuinely new measurement.
        experiment["already_in_test_inputs"]=tuple(Fraction(v) for v in experiment["x"]) in {x for x,_ in test}
    report={"protocol":VERSION,"request":request,"request_sha256":digest(request),
            "status":status,"selected_model":serialized(best),
            "mse":{"train":str(train_error),"validation":str(val_error),"test":str(test_error)},
            "constant_baseline_mse":baseline,"within_preregistered_rmse_tolerance":supported,
            "search":{"attempted_supports":attempted,"singular_supports":singular,"unique_models":len(ranked),
                      "equal_validation_alternatives":len(alternatives),"selection":"validation MSE, fewer terms, lower degree, deterministic coefficient ordering"},
            "alternative":None if alternative is None else {"model":serialized(alternative),"validation_mse":str(metrics[alternative][0])},
            "proposed_experiment":experiment,
            "test_predictions":[{"x":[str(v) for v in x],"observed":str(y),"predicted":str(predict(best,x)),
                                 "residual":str(y-predict(best,x))} for x,y in test],
            "method_for_learner":[
                "Normaliser les grandeurs et consigner les unités originales, les incertitudes et les conditions.",
                "Réserver les données de test avant de comparer les hypothèses ; ne pas les réutiliser pour choisir une formule.",
                "Construire les monômes et résoudre les équations normales sur les données d'apprentissage.",
                "Comparer les erreurs de validation, puis préférer une relation plus simple en cas d'égalité.",
                "Calculer les prédictions sur les données réservées et vérifier les résidus.",
                "Réaliser une nouvelle expérience discriminante si possible et publier les résultats négatifs.",
                "Reproduire la démarche avec un calcul indépendant et vérifier la cohérence dimensionnelle."],
            "limitations":["Recherche bornée à des polynômes rationnels de deux variables au plus.",
                           "Les entrées doivent être dimensionless ou normalisées par l'utilisateur ; aucune unité physique n'est déduite.",
                           "L'ajustement statistique ne prouve ni causalité ni unicité, même si toutes les erreurs sont nulles.",
                           "La tolérance et les partitions sont déclarées par l'utilisateur ; leur indépendance n'est pas vérifiée.",
                           "Aucune preuve de nouveauté bibliographique ou de validité physique."],
            "scientific_discovery_verified":False,"physical_validation":False,"independently_validated":False,
            "eligible_for_teaching_as_fact":False}
    report["sha256"]=digest(report)
    return report

def reproduce(report):
    if not isinstance(report,dict) or "request" not in report or "sha256" not in report:
        raise ValueError("Invalid discovery report")
    payload={k:v for k,v in report.items() if k!="sha256"}
    if digest(payload)!=report["sha256"]:raise ValueError("Report checksum mismatch")
    rerun=discover(report["request"])
    return {"matches":rerun==report,"sha256":rerun["sha256"],"independent_verification":False,
            "scope":"same_implementation_reexecution"}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    if args.request.stat().st_size>65536:parser.error("Input exceeds 64 KiB")
    report=discover(json.loads(args.request.read_text(encoding="utf-8")))
    with args.output.open("x",encoding="utf-8") as f:json.dump(report,f,ensure_ascii=False,indent=2)
    print(json.dumps({"status":report["status"],"mse":report["mse"],"sha256":report["sha256"]},indent=2))
    return 0

if __name__=="__main__":raise SystemExit(main())
