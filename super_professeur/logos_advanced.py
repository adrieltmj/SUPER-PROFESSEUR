"""Bounded causal comparison, inverse problems and exact uncertainty envelopes."""
from fractions import Fraction as F
from itertools import product
from .science import digest
from .math_tools import rational
from .logos_reasoning import bounded,solve
from .sapiens_causal import compare_hypotheses,CausalModel,name_ok

def sealed(data):
    return data|{"report_sha256":digest(data)}

def causal_sensitivity(hypotheses,outcome,treatment,observe=None):
    report=compare_hypotheses(hypotheses,outcome,treatment)
    values=[rational(h["average_causal_effect"]) for h in report["hypotheses"]]
    predictions=[]
    if observe is not None:
        for h in hypotheses:
            model=CausalModel(h["noise"],h["equations"])
            predictions.append({"name":h["name"],"counterfactuals":[
                {"intervention":{treatment:v},**model.query(outcome,observe=observe,intervene={treatment:v},mode="counterfactual")}
                for v in (False,True)]})
    return sealed({"comparison":report,"effect_range":[str(min(values)),str(max(values))],
                   "effect_agreement":min(values)==max(values),"counterfactual_predictions":predictions,
                   "scope":"supplied_hypotheses_only","empirical_causality_verified":False,"selected_hypothesis":None})

INVERSE={"mass_from_energy":{"energy","velocity"},"series_resistance":{"voltage","power","r1"},
         "missing_group_mean":{"n1","n2","mean1","overall"}}

def inverse(goal,inputs):
    if not isinstance(goal,str) or goal not in INVERSE or not isinstance(inputs,dict) or set(inputs)!=INVERSE[goal]:
        raise ValueError("Unknown inverse problem or mismatched inputs")
    v={k:bounded(x) for k,x in inputs.items()}
    status="unique";answer=None;unit="1";check=False
    if goal=="mass_from_energy":
        e,u=v["energy"],v["velocity"];unit="kg"
        if e<0:raise ValueError("Energy must be nonnegative")
        if not u:status="underdetermined" if not e else "inconsistent"
        elif not e:status="inconsistent" # strictly positive mass
        else:
            answer=2*e/u**2;check=answer>0 and answer*u*u/2==e
    elif goal=="series_resistance":
        u,p,r=v["voltage"],v["power"],v["r1"];unit="ohm"
        if p<0 or r<=0:raise ValueError("Nonnegative power and positive resistance required")
        if not p:status="underdetermined" if not u else "inconsistent"
        elif not u:status="inconsistent"
        else:
            candidate=u*u/p-r
            if candidate<=0:status="inconsistent"
            else:answer=candidate;check=p*(r+answer)==u*u
    else:
        n,m,x,y=(v[k] for k in ("n1","n2","mean1","overall"));unit="input_unit"
        if n<=0 or m<0 or n.denominator!=1 or m.denominator!=1:raise ValueError("Invalid group counts")
        if not m:status="underdetermined" if x==y else "inconsistent"
        else:answer=((n+m)*y-n*x)/m;check=n*x+m*answer==(n+m)*y
    if status=="unique" and not check:raise RuntimeError("Inverse substitution failed")
    return sealed({"goal":goal,"status":status,"answer":str(answer) if answer is not None else None,
                   "unit":unit,"substitution_verified":check,"empirical_validation":False})

def correct(goal,inputs,candidate):
    result=solve(goal,inputs)
    if not isinstance(candidate,dict) or set(candidate)!={"answer","unit"}:raise ValueError("Expected candidate answer and unit")
    try:
        numeric=rational(candidate["answer"])==rational(result["answer"])
        unit=candidate["unit"]==result["unit"]
        status="accepted" if numeric and unit else "corrected"
        issues=[] if numeric else ["numeric_mismatch"]
        if not unit:issues.append("unit_mismatch")
    except ValueError:
        status="corrected";issues=["invalid_rational"]
    return sealed({"status":status,"issues":issues,"candidate_sha256":digest(candidate),
                   "verified_answer":result["answer"],"unit":result["unit"],"solver_report_sha256":result["report_sha256"],
                   "model_weights_updated":False,"scientific_claim_verified":False})

def interval(goal,inputs):
    required={"kinetic_energy":{"mass","velocity"},"series_power":{"r1","r2","voltage"}}
    if not isinstance(goal,str) or goal not in required or not isinstance(inputs,dict) or set(inputs)!=required[goal]:
        raise ValueError("Unknown interval goal or mismatched inputs")
    v={}
    for k,p in inputs.items():
        if not isinstance(p,list) or len(p)!=2:raise ValueError("Each input requires two endpoints")
        lo,hi=map(bounded,p)
        if lo>hi:raise ValueError("Reversed interval")
        v[k]=(lo,hi)
    square=lambda p:(F(0) if p[0]<=0<=p[1] else min(x*x for x in p),max(x*x for x in p))
    if goal=="kinetic_energy":
        m=v["mass"]
        if m[0]<=0:raise ValueError("Positive mass interval required")
        u=square(v["velocity"]);lo,hi=m[0]*u[0]/2,m[1]*u[1]/2;unit="J"
    else:
        a,b=v["r1"],v["r2"]
        if a[0]<=0 or b[0]<=0:raise ValueError("Positive resistance intervals required")
        u=square(v["voltage"]);lo,hi=u[0]/(a[1]+b[1]),u[1]/(a[0]+b[0]);unit="W"
    return sealed({"goal":goal,"minimum":str(lo),"maximum":str(hi),"unit":unit,
                   "point_estimate":str(lo) if lo==hi else None,
                   "uncertainty_kind":"exact_range_over_rectangular_input_set",
                   "probability_or_confidence_interval":False,"correlations_modeled":False,
                   "assumptions_verified":False,"physical_validation":False})
