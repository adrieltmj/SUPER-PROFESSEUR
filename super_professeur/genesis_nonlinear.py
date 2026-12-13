"""SUPREME IV: bounded nonlinear simulation and numerical agreement diagnostics.

Finite resolution agreement is not a rigorous error bound. The user supplies
the autonomous polynomial field; this module does not discover physical laws.
"""
import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
from .genesis_discovery import bounded_number
from .genesis_falsification import parse_relation
from .genesis_certificates import checksum,unique_object,reject_constant

VERSION="genesis-nonlinear-simulation-v1"
MAX_STATE=1e6
MAX_DERIVATIVE=1e12
MAX_STEPS=128

class SimulationLimit(ValueError):
    pass

def parse(request):
    fields={"initial","field","duration","steps","agreement_tolerance","invariants","invariant_tolerance"}
    if not isinstance(request,dict) or set(request)!=fields:raise ValueError("Invalid simulation request")
    initial=request["initial"]
    if not isinstance(initial,list) or not 1<=len(initial)<=4:raise ValueError("Use one to four normalized states")
    initial=tuple(bounded_number(v) for v in initial);n=len(initial)
    field=request["field"]
    if not isinstance(field,list) or len(field)!=n:raise ValueError("One derivative polynomial per state")
    def poly(terms):
        _,p=parse_relation({"relation":"eq","terms":terms},n)
        if any(sum(power)>3 for power,_ in p):raise ValueError("Degree at most three")
        return p
    field=tuple(poly(p) for p in field)
    raw=request["invariants"]
    if not isinstance(raw,list) or len(raw)>2:raise ValueError("At most two candidate invariants")
    invariants=tuple(poly(p) for p in raw)
    duration=bounded_number(request["duration"])
    tolerance=bounded_number(request["agreement_tolerance"])
    drift=bounded_number(request["invariant_tolerance"])
    steps=request["steps"]
    if not 0<duration<=20 or type(steps) is not int or not 4<=steps<=MAX_STEPS or tolerance<0 or drift<0:
        raise ValueError("Duration, step count or tolerance outside bounds")
    return initial,field,duration,steps,tolerance,invariants,drift

def lie_derivative(poly,field):
    # Exact coefficient arithmetic for grad(poly) dot field.
    result={}
    for power,c in poly:
        for axis,k in enumerate(power):
            if not k:continue
            derivative=list(power);derivative[axis]-=1
            for q,d in field[axis]:
                exponent=tuple(a+b for a,b in zip(derivative,q))
                result[exponent]=result.get(exponent,Fraction(0))+c*k*d
    return tuple(sorted((p,c) for p,c in result.items() if c))

def evaluate(poly,x):
    return math.fsum(float(c)*math.prod(v**p for v,p in zip(x,powers)) for powers,c in poly)

def checked(values,limit):
    if any(not math.isfinite(v) or abs(v)>limit for v in values):
        raise SimulationLimit("Numerical magnitude or finite-value limit reached")
    return tuple(values)

def integrate(field,initial,duration,steps,refinement,method):
    h=float(duration)/(steps*refinement)
    x=checked(tuple(map(float,initial)),MAX_STATE)
    points=[x]
    def derivative(state):
        checked(state,MAX_STATE)
        return checked(tuple(evaluate(p,state) for p in field),MAX_DERIVATIVE)
    def shifted(state,k,factor):
        return checked(tuple(v+factor*d for v,d in zip(state,k)),MAX_STATE)
    for i in range(steps*refinement):
        a=derivative(x)
        if method=="rk4":
            b=derivative(shifted(x,a,h/2))
            c=derivative(shifted(x,b,h/2))
            d=derivative(shifted(x,c,h))
            x=checked(tuple(v+h*(j+2*k+2*l+m)/6 for v,j,k,l,m in zip(x,a,b,c,d)),MAX_STATE)
        elif method=="heun":
            b=derivative(shifted(x,a,h))
            x=checked(tuple(v+h*(j+k)/2 for v,j,k in zip(x,a,b)),MAX_STATE)
        else:raise ValueError("Unknown integrator")
        if (i+1)%refinement==0:points.append(x)
    return points

def discrepancy(left,right):
    if len(left)!=len(right):raise RuntimeError("Unaligned trajectories")
    return max(abs(a-b) for x,y in zip(left,right) for a,b in zip(x,y))

def simulate(request):
    initial,field,duration,steps,tolerance,invariants,drift=parse(request)
    report={"protocol":VERSION,"request":request,"request_sha256":checksum(request),
            "status":"simulation_unresolved","trajectory":[],"diagnostics":None,
            "invariants":[],"blockers":[],"physical_validation":False,
            "scientific_discovery_verified":False,"independently_validated":False,
            "rigorous_numerical_error_bound":False,"eligible_for_teaching_as_empirical_fact":False,
            "method_for_learner":["Déclarer le champ de dérivées et les conditions initiales.",
                                  "Calculer les trajectoires à trois résolutions avec RK4.",
                                  "Comparer avec la méthode de Heun sur la grille fine.",
                                  "Tester exactement la dérivée de Lie des invariants proposés.",
                                  "Comparer les dérives et les écarts aux tolérances déclarées.",
                                  "Ne pas interpréter l'accord numérique comme une preuve physique ou une borne d'erreur rigoureuse."],
            "limitations":["Champ autonome polynomial fourni, degré total au plus trois, quatre états normalisés au maximum.",
                           "Calcul numérique flottant, horizon maximal vingt, quatre trajectoires bornées.",
                           "Les comparaisons aux instants de la grille commune ne certifient pas les états intermédiaires.",
                           "La stabilité, la précision globale, l'existence sur tout l'intervalle et la validité physique ne sont pas démontrées."]}
    try:
        coarse=integrate(field,initial,duration,steps,1,"rk4")
        medium=integrate(field,initial,duration,steps,2,"rk4")
        fine=integrate(field,initial,duration,steps,4,"rk4")
        alternate=integrate(field,initial,duration,steps,4,"heun")
    except (SimulationLimit,OverflowError):
        report["blockers"].append("numerical_resource_limit")
    else:
        cm=discrepancy(coarse,medium)
        mf=discrepancy(medium,fine)
        cross=discrepancy(fine,alternate)
        report["diagnostics"]={"rk4_coarse_medium_max_difference":cm,
                               "rk4_medium_fine_max_difference":mf,
                               "rk4_heun_fine_max_difference":cross,
                               "refinement_difference_nonincreasing":mf<=cm,
                               "agreement_tolerance":float(tolerance),
                               "integrator_steps":{"rk4_coarse":steps,"rk4_medium":2*steps,
                                                   "rk4_fine":4*steps,"heun_fine":4*steps}}
        if max(cm,mf,cross)>float(tolerance):report["blockers"].append("numerical_disagreement")
        # Floating-point differences can fluctuate near zero; disclose rather
        # than require monotonic differences for numerical agreement.
        for poly in invariants:
            derivative=lie_derivative(poly,field)
            start=evaluate(poly,fine[0])
            observed=max(abs(evaluate(poly,x)-start) for x in fine)
            symbolic=not derivative
            report["invariants"].append({"exact_lie_derivative_zero":symbolic,
                "lie_derivative":[{"powers":list(p),"coefficient":str(c)} for p,c in derivative],
                "initial_value":start,"sampled_max_absolute_drift":observed,
                "within_drift_tolerance":observed<=float(drift)})
            if not symbolic:report["blockers"].append("proposed_invariant_not_symbolically_conserved")
            if observed>float(drift):report["blockers"].append("invariant_drift_exceeds_tolerance")
        report["trajectory"]=[{"t":str(duration*i/steps),"state":list(x)} for i,x in enumerate(fine)]
        report["status"]="numerical_agreement_on_sampled_grid" if not report["blockers"] else "simulation_requires_review"
    report["sha256"]=checksum(report)
    return report

def reproduce(report):
    if not isinstance(report,dict) or not {"request","sha256"}<=report.keys():raise ValueError("Invalid report")
    if checksum({k:v for k,v in report.items() if k!="sha256"})!=report["sha256"]:raise ValueError("Report checksum mismatch")
    new=simulate(report["request"])
    return {"matches":new==report,"sha256":new["sha256"],"independent_verification":False,
            "scope":"same_environment_numerical_reexecution"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("request",type=Path);p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    if args.request.stat().st_size>65536:p.error("Input exceeds 64 KiB")
    request=json.loads(args.request.read_text(encoding="utf-8"),object_pairs_hook=unique_object,parse_constant=reject_constant)
    report=simulate(request)
    with args.output.open("x",encoding="utf-8") as f:json.dump(report,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(json.dumps({k:report[k] for k in ("status","diagnostics","blockers","sha256")},indent=2))
    return 0

if __name__=="__main__":raise SystemExit(main())
