"""GENESIS SUPREME I: controlled scientific workflow over existing specialists.

One normalized polynomial experiment; no automatic discovery claim, no execution
of physical experiments, no model replacement using held-out labels.
"""
import argparse
import json
from pathlib import Path
from .science import digest
from .genesis_discovery import parse as parse_data, discover, bounded_number
from .genesis_falsification import parse as parse_property, find, evaluate, truth
from .genesis_optimization import optimize
from .genesis_certificates import verify, unique_object, reject_constant
from .genesis_experiments import parse as parse_plan, design

VERSION="genesis-supreme-workflow-v1"
FIELDS={"experiment","domain","assumptions","relation","threshold","optimization_sense",
        "optimization_tolerance","candidates","budget","max_measurements","model_uncertainty"}

def prepare(request):
    if not isinstance(request,dict) or set(request)!=FIELDS:
        raise ValueError("Invalid research workflow request")
    n,_,_,_,groups=parse_data(request["experiment"])
    threshold=bounded_number(request["threshold"])
    tolerance=bounded_number(request["optimization_tolerance"])
    if tolerance<0 or request["optimization_sense"] not in ("minimize","maximize"):
        raise ValueError("Invalid optimization configuration")
    domain,assumptions,_=parse_property({"domain":request["domain"],"assumptions":request["assumptions"],
        "claim":{"relation":request["relation"],"terms":[{"powers":[0]*n,"coefficient":str(-threshold)}]}})
    if len(domain)!=n:raise ValueError("Domain dimension differs from experiment")
    # Validate all declared measurement settings before any model fitting.
    dummy=[{"id":i,"terms":[{"powers":[0]*n,"coefficient":str(j)}],"uncertainty":request["model_uncertainty"]}
           for j,i in enumerate(("Selected","Alternative"))]
    plan_request={"variables":n,"hypotheses":dummy,"candidates":request["candidates"],
                  "budget":request["budget"],"max_measurements":request["max_measurements"]}
    _,candidates,_,_=parse_plan(plan_request)
    known={x for rows in groups.values() for x,_ in rows}
    for point,_,_ in candidates.values():
        if point in known:raise ValueError("Proposed measurement is already observed")
        if not all(lo<=v<=hi for v,(lo,hi) in zip(point,domain)):
            raise ValueError("Measurement outside declared analysis domain")
        if not all(truth(r,evaluate(p,point)) for r,p in assumptions):
            raise ValueError("Measurement violates a declared assumption")
    return n,threshold,plan_request

def fits_downstream(model):
    try:
        for term in model:bounded_number(term["coefficient"])
    except ValueError:return False
    return True

def run(request):
    n,threshold,plan_request=prepare(request)
    induction=discover(request["experiment"])
    report={"protocol":VERSION,"request":request,"request_sha256":digest(request),
            "status":"stopped_after_induction","induction":induction,
            "property":None,"property_verification":None,"optimization":None,
            "optimization_verification":None,"experiment_design":None,
            "steps":[{"stage":"induction","status":induction["status"],"sha256":induction["sha256"]}],
            "blockers":[],"scientific_discovery_verified":False,"empirical_validation":False,
            "external_independent_review":False,"eligible_for_teaching_as_fact":False,
            "automatic_promotion":False,
            "limitations":["One or two normalized variables, bounded polynomial family.",
                           "The mathematical certificates describe a fitted model, not a physical law.",
                           "The user declares measurement uncertainties, feasible settings and assumptions.",
                           "The chosen model is never replaced after seeing test responses.",
                           "No experiment execution, external review or novelty search."],
            "method_for_learner":["Déclarer les observations, les limites et la propriété à examiner.",
                                  "Retrouver une formule et la confronter aux données réservées.",
                                  "Chercher un contre-exemple et examiner les bornes de la formule sur le domaine.",
                                  "Contrôler les certificats avec une autre implémentation.",
                                  "Concevoir une nouvelle mesure et effectuer une reproduction indépendante."]}
    def finish(status):
        report["status"]=status
        report["sha256"]=digest(report)
        return report
    if not induction["within_preregistered_rmse_tolerance"]:
        report["blockers"].append("induction_outside_declared_tolerance")
        return finish("stopped_after_induction")
    selected=induction["selected_model"]
    if not fits_downstream(selected):
        report["blockers"].append("selected_coefficients_outside_certificate_bounds")
        return finish("downstream_resource_limit")
    claim={"relation":request["relation"],"terms":[*selected,{"powers":[0]*n,"coefficient":str(-threshold)}]}
    prop=find({"domain":request["domain"],"assumptions":request["assumptions"],"claim":claim})
    # Fail closed if mathematical certificate cannot be verified. No report
    # that marks this stage complete is emitted after a verifier exception.
    verification=verify(prop)
    report["property"]=prop;report["property_verification"]=verification
    report["steps"].append({"stage":"property","status":prop["status"],"sha256":prop["sha256"]})
    opt=optimize({"domain":request["domain"],"constraints":request["assumptions"],"objective":selected,
                  "sense":request["optimization_sense"],"tolerance":request["optimization_tolerance"],"feasible_points":[]})
    verification=verify(opt)
    report["optimization"]=opt;report["optimization_verification"]=verification
    report["steps"].append({"stage":"optimization","status":opt["status"],"sha256":opt["sha256"]})
    # No use of validation/test results to select an alternative after fitting.
    alternative=induction["alternative"]
    if alternative is None:
        report["blockers"].append("no_competing_model")
    elif not fits_downstream(alternative["model"]):
        report["blockers"].append("alternative_coefficients_outside_design_bounds")
    else:
        plan_request["hypotheses"]=[{"id":name,"terms":model,"uncertainty":request["model_uncertainty"]}
                                   for name,model in (("Selected",selected),("Alternative",alternative["model"]))]
        plan=design(plan_request)
        report["experiment_design"]=plan
        report["steps"].append({"stage":"experiment_design","status":plan["status"],"sha256":plan["sha256"]})
        if not plan["selected_measurements"]:report["blockers"].append("no_discriminating_measurement")
    if prop["status"]!="property_proved_on_declared_domain":
        report["blockers"].append("property_not_proved_with_feasible_witness")
    if not opt["within_declared_optimality_tolerance"]:
        report["blockers"].append("optimization_not_certified_to_tolerance")
    if induction["status"]=="ambiguous_candidates":
        report["blockers"].append("induction_ambiguous")
    return finish("research_plan_with_open_questions" if report["blockers"] else "mathematical_workflow_completed")

def reproduce(report):
    if not isinstance(report,dict) or not {"request","sha256"}<=report.keys():
        raise ValueError("Invalid workflow report")
    if digest({k:v for k,v in report.items() if k!="sha256"})!=report["sha256"]:
        raise ValueError("Workflow checksum mismatch")
    result=run(report["request"])
    return {"matches":result==report,"sha256":result["sha256"],"independent_verification":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("request",type=Path);p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    if args.request.stat().st_size>65536:p.error("Input exceeds 64 KiB")
    request=json.loads(args.request.read_text(encoding="utf-8"),object_pairs_hook=unique_object,parse_constant=reject_constant)
    report=run(request)
    with args.output.open("x",encoding="utf-8") as f:json.dump(report,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(json.dumps({k:report[k] for k in ("status","steps","blockers","sha256")},indent=2))
    return 0

if __name__=="__main__":raise SystemExit(main())
