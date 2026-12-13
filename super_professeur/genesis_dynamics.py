"""GENESIS IV: identify bounded autonomous affine ODE candidates.

Midpoint secants approximate derivatives. For an affine field, implicit midpoint
rollout solves a rational linear system at each step, not the exact continuous
ODE in general. Test states never fit or select the field.
"""
import argparse
from fractions import Fraction
import json
from pathlib import Path
from .genesis_discovery import PARTS, bounded_number, fit_candidates, predict, solve, serialized
from .science import digest

VERSION="genesis-affine-dynamics-v1"
MAX_POINTS=13
MAX_STATE_BITS=256
MAX_COEFFICIENT_BITS=128

def bounded(value,bits):
    return abs(value.numerator).bit_length()<=bits and value.denominator.bit_length()<=bits

def parse(request):
    if not isinstance(request,dict) or set(request)!={"variables","max_terms","derivative_tolerance","trajectory_tolerance","trajectories"}:
        raise ValueError("Invalid dynamic experiment")
    n,terms=request["variables"],request["max_terms"]
    if type(n) is not int or not 1<=n<=2 or type(terms) is not int or not 1<=terms<=n+1:
        raise ValueError("Use one or two normalized state variables and at most n+1 terms")
    derivative_tol=bounded_number(request["derivative_tolerance"])
    trajectory_tol=bounded_number(request["trajectory_tolerance"])
    if derivative_tol<0 or trajectory_tol<0:raise ValueError("Negative tolerance")
    trajectories=request["trajectories"]
    if not isinstance(trajectories,dict) or set(trajectories)!=set(PARTS):
        raise ValueError("Separate train, validation and test trajectories required")
    groups={};initial=set()
    for part in PARTS:
        rows=trajectories[part]
        if not isinstance(rows,list) or not (5 if part=="train" else 3)<=len(rows)<=MAX_POINTS:
            raise ValueError("Trajectory length outside bounds")
        parsed=[]
        for row in rows:
            if not isinstance(row,dict) or set(row)!={"t","x"} or not isinstance(row["x"],list) or len(row["x"])!=n:
                raise ValueError("Invalid state observation")
            t=bounded_number(row["t"]);x=tuple(bounded_number(v) for v in row["x"])
            if parsed and not Fraction(1,1000)<=t-parsed[-1][0]<=10:
                raise ValueError("Time steps must be increasing and between 1/1000 and 10")
            parsed.append((t,x))
        if parsed[0][1] in initial:raise ValueError("Use distinct initial states across trajectories")
        initial.add(parsed[0][1]);groups[part]=parsed
    return n,terms,derivative_tol,trajectory_tol,groups

def transitions(trajectory,component):
    return [(tuple((a+b)/2 for a,b in zip(x,y)),(y[component]-x[component])/(s-t))
            for (t,x),(s,y) in zip(trajectory,trajectory[1:])]

def affine(models,n):
    matrix=[[Fraction(0) for _ in range(n)] for _ in range(n)]
    intercept=[Fraction(0) for _ in range(n)]
    for i,model in enumerate(models):
        for p,c in model:
            if not bounded(c,MAX_COEFFICIENT_BITS):raise ValueError("Coefficient resource bound")
            if sum(p)==0:intercept[i]=c
            elif sum(p)==1:matrix[i][p.index(1)]=c
            else:raise ValueError("Only affine vector fields")
    return matrix,intercept

def midpoint_step(matrix,intercept,state,h):
    n=len(state)
    left=[[Fraction(i==j)-h*matrix[i][j]/2 for j in range(n)] for i in range(n)]
    right=[state[i]+h*intercept[i]+h*sum((matrix[i][j]*state[j] for j in range(n)),Fraction(0))/2 for i in range(n)]
    result=solve(left,right)
    if result is None:return None,"singular_midpoint_step"
    if not all(bounded(v,MAX_STATE_BITS) for v in result):return None,"state_resource_bound"
    # Check the discrete midpoint equation by substitution.
    mid=[(a+b)/2 for a,b in zip(state,result)]
    for i in range(n):
        derivative=intercept[i]+sum((matrix[i][j]*mid[j] for j in range(n)),Fraction(0))
        if result[i]-state[i]!=h*derivative:raise RuntimeError("Midpoint residual check failed")
    return result,None

def rollout(matrix,intercept,initial,times):
    state=initial;predictions=[]
    for t,s in zip(times,times[1:]):
        state,reason=midpoint_step(matrix,intercept,state,s-t)
        if reason:return None,reason
        predictions.append(state)
    return predictions,None

def evaluate_trajectory(matrix,intercept,trajectory):
    initial=trajectory[0][1]
    predictions,reason=rollout(matrix,intercept,initial,[t for t,_ in trajectory])
    if reason:return {"status":"rollout_unresolved","reason":reason,"mse":None,"predictions":[]}
    records=[];squared=Fraction(0);baseline=Fraction(0)
    for (t,actual),pred in zip(trajectory[1:],predictions):
        residual=[a-b for a,b in zip(actual,pred)]
        squared+=sum((r*r for r in residual),Fraction(0))
        baseline+=sum(((a-b)**2 for a,b in zip(actual,initial)),Fraction(0))
        records.append({"t":str(t),"observed":[str(v) for v in actual],"predicted":[str(v) for v in pred],
                        "residual":[str(v) for v in residual]})
    count=len(predictions)*len(initial)
    error=squared/count
    return {"status":"completed","mse":str(error),"persistence_baseline_mse":str(baseline/count),"predictions":records,
            "initial_state_only":True,"discrete_step_residuals_verified":True}

def discover(request):
    n,terms,dtol,stol,groups=parse(request)
    models=[];components=[]
    for i in range(n):
        train=transitions(groups["train"],i)
        validation=transitions(groups["validation"],i)
        ranked,metrics,attempted,singular=fit_candidates(train,validation,n,1,terms)
        best=ranked[0];val,training=metrics[best]
        models.append(best)
        components.append({"component":i,"derivative_model":serialized(best),
                           "train_secant_mse":str(training),"validation_secant_mse":str(val),
                           "attempted_supports":attempted,"singular_supports":singular,
                           "equal_validation_alternatives":sum(metrics[m][0]==val for m in ranked[1:]),
                           "alternative":None if len(ranked)<2 else {"model":serialized(ranked[1]),"validation_secant_mse":str(metrics[ranked[1]][0])}})
    # Freeze all components using only development trajectories before any rollout.
    report={"protocol":VERSION,"request":request,"request_sha256":digest(request),
            "components":components,"status":"candidate_not_supported",
            "rollouts":{},"within_declared_tolerances":False,
            "selection":"componentwise validation secant MSE, then simpler model",
            "integration":"implicit_midpoint_rational_discrete_steps",
            "scientific_discovery_verified":False,"physical_validation":False,"independently_validated":False,
            "eligible_for_teaching_as_fact":False,
            "method_for_learner":["Normaliser les états et le temps, consigner les incertitudes.",
                                  "Réserver des trajectoires entières avec des conditions initiales distinctes.",
                                  "Approximer les dérivées par les sécantes entre observations et utiliser les états moyens.",
                                  "Ajuster les champs affines par moindres carrés et choisir les termes sur la validation.",
                                  "Résoudre les équations implicites du point milieu à chaque pas sans réinjecter les observations futures.",
                                  "Comparer les trajectoires et le modèle de persistance, puis refaire l'expérience à pas plus fin et avec un solveur indépendant."],
            "limitations":["Un ou deux états normalisés, champ autonome affine uniquement.",
                           "Les sécantes sont des approximations de dérivées; le point milieu n'est pas en général la solution continue exacte.",
                           "Les conditions initiales différentes ne prouvent pas l'indépendance des mesures.",
                           "Les tolérances sont déclarées, aucune dimension physique ni causalité n'est déduite.",
                           "Aucune garantie de stabilité continue ou de nouveauté scientifique."]}
    try:matrix,intercept=affine(models,n)
    except ValueError:
        report["status"]="coefficient_resource_bound"
    else:
        report["matrix"]=[[str(v) for v in row] for row in matrix]
        report["intercept"]=[str(v) for v in intercept]
        report["rollouts"]={part:evaluate_trajectory(matrix,intercept,groups[part]) for part in PARTS}
        derivative_ok=all(Fraction(c[k])<=dtol*dtol for c in components for k in ("train_secant_mse","validation_secant_mse"))
        completed=all(r["status"]=="completed" for r in report["rollouts"].values())
        trajectory_ok=completed and all(Fraction(r["mse"])<=stol*stol for r in report["rollouts"].values())
        supported=derivative_ok and trajectory_ok
        report["within_declared_tolerances"]=supported
        if not completed:report["status"]="rollout_unresolved"
        elif supported:
            report["status"]="ambiguous_candidates" if any(c["equal_validation_alternatives"] for c in components) else "candidate_supported_on_supplied_data"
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
    print(json.dumps({"status":result["status"],"components":result["components"],"sha256":result["sha256"]},indent=2))
    return 0

if __name__=="__main__":raise SystemExit(main())
