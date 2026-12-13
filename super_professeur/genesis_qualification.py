"""SUPREME X: executable internal qualification and conservative readiness audit.

Synthetic, exposed cases are regression diagnostics, not external qualifications.
Never launches training or promotes a model.
"""
import argparse
from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from .genesis_certificates import checksum,verify,CertificateError
from .genesis_supreme import run
from .genesis_external import predict,score
from .genesis_dimensional_multivariate import discover as dimensional
from .genesis_nonlinear import simulate
from .genesis_multicriteria import analyze
from .genesis_revision import propose,score as score_revision
from .genesis_discovery import discover
from .genesis_memory import ResearchJournal
from .genesis_analogy import explore
from .genesis_learning import ResearchPractice
from .storage import Store

VERSION="genesis-internal-qualification-v1"
ROOT=Path(__file__).resolve().parent.parent
FILES=("genesis_qualification.py","genesis_supreme.py","genesis_external.py",
       "genesis_dimensional_multivariate.py","genesis_dimensions.py","genesis_multivariate.py",
       "genesis_nonlinear.py","genesis_multicriteria.py","genesis_revision.py","genesis_memory.py",
       "genesis_analogy.py","genesis_learning.py","genesis_discovery.py","genesis_falsification.py",
       "genesis_optimization.py","genesis_certificates.py","genesis_experiments.py","science.py",
       "storage.py","math_tools.py","sapiens_dimensions.py","sapiens_causal.py")
def fixture(name):
    return json.loads((ROOT/"benchmarks"/("genesis_"+name+"_example.json")).read_text(encoding="utf-8"))

def fingerprint():
    return checksum({n:sha256((ROOT/"super_professeur"/n).read_bytes()).hexdigest() for n in FILES})

def workflow_checks():
    request=fixture("supreme");r=run(request)
    bad=deepcopy(request);bad["experiment"]["observations"]["test"][0]["y"]="999"
    failed=run(bad)
    forged=deepcopy(r["optimization"]);forged["optimum_bounds"]["lower"]="999"
    forged["sha256"]=checksum({k:v for k,v in forged.items() if k!="sha256"})
    rejected=False
    try:verify(forged)
    except CertificateError:rejected=True
    return {"exact_holdout":r["induction"]["mse"]["test"]=="0",
            "certified_optimum":r["optimization"]["optimum_bounds"]=={"lower":"1","upper":"1"},
            "property_certificate":r["property_verification"]["result"]["mathematical_proof"],
            "failed_holdout_stops":failed["property"] is None and failed["status"]=="stopped_after_induction",
            "forged_certificate_rejected":rejected}

def sheet_fixture():
    def row(x):return {"x":[str(x)],"y":str(x*x+1)}
    qs=[{"id":f"q{x}","x":[str(x)]} for x in range(12,20)]
    key={"suite":"internal-x","answers":[{"id":q["id"],"y":str(int(q["x"][0])**2+1)} for q in qs]}
    sheet={"suite":"internal-x","declared_author":"project synthetic fixture","key_sha256":checksum(key),
           "variables":1,"degree":2,"max_terms":2,"tolerance":"0","development":{
           "train":[row(x) for x in range(4,9)],"validation":[row(x) for x in (9,10,11)]},"questions":qs}
    old=discover({"variables":1,"degree":1,"max_terms":2,"tolerance":"0","observations":{
                  "train":[row(x) for x in range(-5,0)],"validation":[row(x) for x in (0,1)],"test":[row(x) for x in (2,3)]}})
    return old,sheet,key

def external_checks():
    _,s,k=sheet_fixture();p=predict(s);r=score(s,k,p,predictions_sha256=checksum(p))
    forged=deepcopy(p);forged["predictions"][0]["candidate"]="999"
    rejected=False
    try:score(s,k,forged,predictions_sha256=checksum(forged))
    except ValueError:rejected=True
    return {"reserved_prediction_8_of_8":r["candidate"]=={"mse":"0","within_tolerance":8},
            "task_gate":r["proposed_task_gate_passed"],"rehashed_forgery_rejected":rejected,
            "no_false_independence":r["independent_validation"] is False}

def dimensional_checks():
    def rows(points):
        return [{"x":[str(1000*m),str(a),str(z)],"y":str(m*a*z)} for m,a,z in points]
    request={"experiment":{"variables":3,"degree":3,"max_terms":1,"tolerance":"0","observations":{
        "train":rows(product((1,2),repeat=3)),"validation":rows([(3,1,1),(1,3,2),(2,1,3)]),
        "test":rows([(4,1,2),(1,4,1),(2,2,4)])}},
        "input_units":["g","m/s^2","1"],"output_unit":"N","coefficient_units":["1"]}
    r=dimensional(request);bad=deepcopy(request);bad["output_unit"]="s";abstain=dimensional(bad)
    return {"exact_unit_conversion_and_fit":r["mse_si_squared"]["test"]=="0" and r["selected_model"][0]["powers"]==[1,1,1],
            "incompatible_dimensions_abstain":abstain["selected_model"] is None}

def nonlinear_checks():
    d=fixture("nonlinear");r=simulate(d);x,v=r["trajectory"][-1]["state"]
    bad=deepcopy(d);bad["steps"]=4;bad["agreement_tolerance"]="0"
    return {"analytic_reference":abs(x-math.cos(1))<1e-8 and abs(v+math.sin(1))<1e-8,
            "symbolic_invariant":r["invariants"][0]["exact_lie_derivative_zero"],
            "disagreement_not_certified":simulate(bad)["status"]=="simulation_requires_review",
            "no_rigorous_bound_claim":r["rigorous_numerical_error_bound"] is False}

def multicriteria_checks():
    d=fixture("multicriteria");r=analyze(d)
    d["weights"]={"cost":"1/5","accuracy":"4/5"}
    weighted=analyze(d)
    d["options"][3]["values"]={"cost":["0","80"],"accuracy":["95","100"]}
    return {"tradeoff_not_arbitrary_choice":r["robust_pareto"]["nondominated"]==["A","B"] and r["selected_option"] is None,
            "declared_weights":weighted["selected_option"]=="B",
            "uncertain_competitor_blocks":analyze(d)["selected_option"] is None}

def revision_checks():
    old,s,k=sheet_fixture();p=propose(old,s);r=score_revision(old,s,k,p,proposal_sha256=checksum(p))
    bad=deepcopy(k)
    for item in bad["answers"]:item["y"]="999"
    other=deepcopy(s);other["key_sha256"]=checksum(bad);p2=propose(old,other)
    failed=score_revision(old,other,bad,p2,proposal_sha256=checksum(p2))
    return {"fresh_revision":r["status"]=="revision_supported_on_supplied_data" and r["candidate"]["mse"]=="0",
            "reserved_labels_do_not_refit":p["predictions"]==p2["predictions"],
            "failed_revision_quarantined":failed["status"]=="revision_not_qualified" and failed["automatic_promotion"] is False}

def make_store(directory):
    store=Store(str(Path(directory)/"qualification.sqlite3"));store.initialize()
    with store.connect() as db:
        db.executemany("INSERT INTO users(id,username,password_hash,created_at) VALUES(?,?,?,?)",
                       [(1,"test_one","unused",0),(2,"test_two","unused",0)])
    return store

def memory_checks():
    with TemporaryDirectory() as tmp:
        store=make_store(tmp);j=ResearchJournal(store,clock=lambda:0);j.initialize()
        a=j.hypothesis(1,"motion","A hypothesis","Normalized system",expected_head=None)
        r={"protocol":"internal-test","status":"failed"};r["sha256"]=checksum(r)
        b=j.record_evidence(1,"motion",r,expected_head=a["sha256"])
        c=j.revise(1,"motion","Revised hypothesis","Failed result",expected_head=b["sha256"])
        history=j.history(1)
        return {"negative_evidence_retained":[e["kind"] for e in history["events"]]==["hypothesis","evidence","revision"],
                "owner_isolation":not j.history(2)["events"],
                "anchored_history":j.audit(1,expected_head=c["sha256"])["external_head_matched"],
                "training_quarantine":all(e["eligible_for_neural_training"] is False for e in history["events"])}

def analogy_checks():
    d=fixture("analogy");r=explore(d);d["target"]["initial"]=["1"]
    return {"exact_mapping":r["selected_mapping"]["coordinate_scales"]==["3"] and r["selected_mapping"]["time_scale"]=="2",
            "incompatible_context":explore(d)["status"]=="field_identity_without_matching_context",
            "no_physical_equivalence_claim":r["physical_equivalence_verified"] is False}

def teaching_checks():
    with TemporaryDirectory() as tmp:
        p=ResearchPractice(make_store(tmp),clock=lambda:0,draw=lambda n:0);p.initialize()
        issued=p.issue(1);ident=issued["id"]
        first=p.submit(1,ident,1,{"a":"2","b":"1","prediction":"11"})
        resume=p.progress(1,ident)
        second=p.submit(1,ident,2,{"x":"1/2","value":"-3/4"})
        third=p.submit(1,ident,3,{"a":"3","b":"1","prediction":"22","compatible":True})
        return {"no_answer_key_in_issue":"answers" not in issued and "correction" not in issued,
                "resume_current_stage":resume["next_stage"]==2 and resume["next_question"]["stage"]=="refutation",
                "three_stages_correct":all(r["feedback"]["correct"] for r in (first,second,third)) and third["completed"],
                "no_mastery_claim":third["mastery_verified"] is False and third["unaided_work_verified"] is False}

DOMAINS=(("I_orchestration",workflow_checks),("II_reserved_evaluation",external_checks),
         ("III_dimensional_search",dimensional_checks),("IV_simulation",nonlinear_checks),
         ("V_multicriteria",multicriteria_checks),("VI_revision",revision_checks),
         ("VII_memory",memory_checks),("VIII_analogy",analogy_checks),("IX_teaching",teaching_checks))

def audit():
    domains=[]
    for name,fn in DOMAINS:
        try:
            checks=fn()
            if not checks or any(type(v) is not bool for v in checks.values()):raise RuntimeError("Invalid check result")
            domains.append({"domain":name,"checks":checks,"passed":all(checks.values())})
        except Exception as exc:
            domains.append({"domain":name,"checks":{},"passed":False,"error_type":type(exc).__name__,"error":str(exc)[:300]})
    passed=all(d["passed"] for d in domains)
    report={"protocol":VERSION,"implementation_sha256":fingerprint(),"domains":domains,
            "internal_domains_passed":sum(d["passed"] for d in domains),"internal_domains_total":len(domains),
            "checks_passed":sum(sum(d["checks"].values()) for d in domains),
            "checks_total":sum(len(d["checks"]) for d in domains),
            "internal_regression_gate_passed":passed,
            "readiness":{"internal_scientific_regression":passed,
                         "complete_current_ci_verified":False,
                         "licensed_corpus_and_split_audit_verified":False,
                         "external_sealed_reasoning_evaluation_verified":False,
                         "frozen_training_environment_and_restart_verified":False,
                         "new_objective_gradient_dry_run_verified":False,
                         "predeclared_neural_baselines_and_acceptance_verified":False,
                         "paid_compute_authorized":False},
            "technical_pilot_ready":False,"neural_quality_qualified":False,
            "independent_validation":False,"scientific_discovery_verified":False,
            "automatic_promotion":False,
            "limitations":["Internal synthetic cases are visible to developers and are not independent.",
                           "The readiness fields deliberately remain unverified until a separate evidence audit; no user-supplied Boolean override.",
                           "This report does not query GitHub Actions, train a neural model, or certify the whole system.",
                           "A later readiness decision requires independently sourced evidence tied to the exact training configuration."]}
    report["sha256"]=checksum(report)
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True);args=p.parse_args()
    report=audit()
    with args.output.open("x",encoding="utf-8") as f:json.dump(report,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return 0 if report["internal_regression_gate_passed"] else 1

if __name__=="__main__":raise SystemExit(main())
