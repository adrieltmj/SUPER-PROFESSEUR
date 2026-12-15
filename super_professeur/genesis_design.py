"""Bounded multilayer conduction design and prospective reproduction dossier."""
from fractions import Fraction as F
from itertools import combinations_with_replacement
import re
from .genesis_discovery import number
from .science import digest

def seal(data):return data|{"report_sha256":digest(data)}

def design(area,delta_t,max_heat,max_thickness,max_cost,materials):
    A,dt,H,D,C=map(number,(area,delta_t,max_heat,max_thickness,max_cost))
    if A<=0 or dt<=0 or H<0 or D<=0 or C<0:raise ValueError("Invalid design constraints")
    if not isinstance(materials,list) or not 1<=len(materials)<=12:raise ValueError("Expected 1–12 declared layer options")
    options={}
    for m in materials:
        if not isinstance(m,dict) or set(m)!={"id","conductivity","thickness","cost_per_m2"} or not isinstance(m["id"],str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,40}",m["id"]) or m["id"] in options:
            raise ValueError("Invalid or duplicate layer")
        k,d,c=map(number,(m["conductivity"],m["thickness"],m["cost_per_m2"]))
        if k<=0 or d<=0 or c<0:raise ValueError("Invalid layer parameters")
        options[m["id"]]=(k,d,c)
    rows=[]
    for n in (1,2):
        for names in combinations_with_replacement(sorted(options),n):
            resistance=sum(options[i][1]/options[i][0] for i in names)
            thickness=sum(options[i][1] for i in names)
            cost=A*sum(options[i][2] for i in names)
            heat=A*dt/resistance
            if heat*sum(options[i][1]/(A*options[i][0]) for i in names)!=dt:raise RuntimeError("Conduction identity failed")
            rows.append({"layers":list(names),"heat_W":str(heat),"thickness_m":str(thickness),
                         "cost":str(cost),"area_resistance_m2_K_W":str(resistance),
                         "feasible":heat<=H and thickness<=D and cost<=C})
    feasible=[r for r in rows if r["feasible"]]
    def metrics(r):return tuple(F(r[k]) for k in ("cost","heat_W","thickness_m"))
    def dominates(a,b):
        x,y=metrics(a),metrics(b)
        return all(i<=j for i,j in zip(x,y)) and any(i<j for i,j in zip(x,y))
    front=[r for r in feasible if not any(dominates(s,r) for s in feasible)]
    front.sort(key=lambda r:(metrics(r),r["layers"]))
    inputs={"area":str(A),"delta_t":str(dt),"max_heat":str(H),"max_thickness":str(D),"max_cost":str(C),
            "materials":[{"id":i,"conductivity":str(k),"thickness":str(d),"cost_per_m2":str(c)} for i,(k,d,c) in sorted(options.items())]}
    return seal({"version":"genesis-layer-design-v1","inputs":inputs,"candidates":rows,"pareto_front":front,
                 "selected":front[0] if front else None,"evaluated_candidates":len(rows),
                 "selection_rule":"minimum_cost_then_heat_then_thickness_then_layer_ids",
                 "optimal_only_on_declared_finite_grid":True,
                 "assumptions":["Steady one-dimensional conduction","Constant conductivity","Perfect thermal contact","No convection, radiation, moisture or thermal bridges"],
                 "material_data_verified":False,"novelty_verified":False,"construction_safety_certified":False})

def register(design_report,temperature_differences,tolerance="0"):
    if not isinstance(design_report,dict) or not isinstance(design_report.get("inputs"),dict):raise ValueError("Expected design report")
    try:expected=design(**design_report["inputs"])
    except TypeError as exc:raise ValueError("Invalid design inputs") from exc
    if expected!=design_report or expected["selected"] is None:raise ValueError("Valid feasible design required")
    if not isinstance(temperature_differences,list) or not 2<=len(temperature_differences)<=12:raise ValueError("Expected 2–12 prospective temperature differences")
    grid=sorted(map(number,temperature_differences));tol=number(tolerance)
    if len(set(grid))!=len(grid) or any(x<=0 for x in grid) or tol<0:raise ValueError("Unique positive temperature differences and nonnegative tolerance required")
    A=F(expected["inputs"]["area"]);R=F(expected["selected"]["area_resistance_m2_K_W"])
    data={"version":"genesis-layer-registration-v1","design":expected,"temperature_differences":list(map(str,grid)),
          "tolerance":str(tol),"predictions_W":[str(A*x/R) for x in grid],
          "independent_timestamp_verified":False,"experiment_performed":False}
    return data|{"commitment_sha256":digest(data)}

def verify_registration(registration):
    if not isinstance(registration,dict) or registration.get("version")!="genesis-layer-registration-v1":raise ValueError("Invalid registration")
    try:expected=register(registration["design"],registration["temperature_differences"],registration["tolerance"])
    except KeyError as exc:raise ValueError("Missing registration data") from exc
    if expected!=registration:raise ValueError("Registration mismatch")
    return expected

def compare(registration,observations):
    reg=verify_registration(registration);grid=list(map(F,reg["temperature_differences"]))
    if not isinstance(observations,list) or len(observations)!=len(grid):raise ValueError("Complete registered observations required")
    found={}
    for r in observations:
        if not isinstance(r,dict) or set(r)!={"delta_t","heat_W"}:raise ValueError("Invalid observation")
        x,y=map(number,(r["delta_t"],r["heat_W"]))
        if x in found or y<0:raise ValueError("Duplicate point or negative heat loss")
        found[x]=y
    if set(found)!=set(grid):raise ValueError("Observed grid differs from registration")
    tol=F(reg["tolerance"]);rows=[]
    for x,p in zip(grid,map(F,reg["predictions_W"])):
        y=found[x];error=y-p
        rows.append({"delta_t":str(x),"heat_W":str(y),"predicted_W":str(p),"residual_W":str(error),"within_tolerance":abs(error)<=tol})
    return seal({"registration_sha256":reg["commitment_sha256"],"observations":[{"delta_t":str(x),"heat_W":str(found[x])} for x in grid],
                 "comparisons":rows,"mean_squared_error_W2":str(sum(F(r["residual_W"])**2 for r in rows)/len(rows)),
                 "status":"not_refuted_by_supplied_measurements" if all(r["within_tolerance"] for r in rows) else "fails_declared_tolerance",
                 "observation_provenance_verified":False,"physical_validation":False})

def reproduction(registration,report,external_predictions,reviewer):
    if not isinstance(report,dict) or "observations" not in report:raise ValueError("Invalid comparison report")
    reg=verify_registration(registration)
    expected=compare(reg,report["observations"])
    if expected!=report:raise ValueError("Comparison report mismatch")
    if not isinstance(reviewer,str) or not 1<=len(reviewer.strip())<=120:raise ValueError("Reviewer declaration required")
    if not isinstance(external_predictions,list) or len(external_predictions)!=len(reg["predictions_W"]):
        raise ValueError("Complete externally supplied predictions required")
    from .math_tools import rational
    # Accept exact predictions beyond the observation input magnitude budget.
    external=list(map(rational,external_predictions));matches=external==list(map(F,reg["predictions_W"]))
    return seal({"registration_sha256":reg["commitment_sha256"],"comparison_sha256":report["report_sha256"],
                 "same_implementation_reproduced":True,"external_predictions_sha256":digest(external_predictions),
                 "external_predictions_match":matches,"declared_reviewer":reviewer.strip(),
                 "reviewer_identity_verified":False,"independent_method_verified":False,"physical_validation":False,
                 "scientific_novelty_verified":False,"eligible_for_teaching_as_discovery":False,
                 "transmission_status":"candidate_for_independent_review_only"})
