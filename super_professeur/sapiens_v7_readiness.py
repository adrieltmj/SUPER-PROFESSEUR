"""V7 cross-stage readiness audit: archived evidence and software only."""
import argparse
import json
from pathlib import Path
from .sapiens_curriculum import digest
from .sapiens_v6_r1_approval import verified_preflight,PLAN_SHA,REPORT_SHA
from .sapiens_v6_error_audit import audit_experiment,audit_differences
from .sapiens_v7_audit import analyze_archive
from .sapiens_v7_gradients import analyze as gradients
from .sapiens_v7_reasoning import analyze as reasoning
from .sapiens_v7_corpus import generate,audit
from .sapiens_v7_progression import audit_plan
from .sapiens_v7_exploration import plan
from .sapiens_v7_runner import feasible_arm_seconds
from .sapiens_v7_approval import TRAINING_ENABLED
from .sapiens_v7_qualification import EVALUATION_ENABLED

def audit_readiness(v3,v5,diagnostic,r2):
    if TRAINING_ENABLED is not False or EVALUATION_ENABLED is not False:raise ValueError("Unexpected activation")
    prior=verified_preflight(diagnostic,v3,PLAN_SHA,REPORT_SHA)
    historical=audit_experiment(v3,v5)
    if audit_differences(prior["source_audit"],historical):raise ValueError("Historical replay mismatch")
    forensic=analyze_archive(r2,v3,diagnostic);g=gradients(r2,v3,diagnostic);r=reasoning(r2,v3,diagnostic)
    corpus=audit(generate());progress=audit_plan();p=plan()
    if p["parent_plan_sha256"]!=PLAN_SHA or p["execution_authorized"] is not False or p["max_total_updates"]!=48 or progress["changes_policy_pilot"]:
        raise ValueError("Pilot changed or activated")
    return {"plan_sha256":digest(p),"historical_audit_sha256":digest(historical),
            "forensic_audit_sha256":digest(forensic),"gradient_audit_sha256":digest(g),
            "reasoning_audit_sha256":digest(r),"corpus":corpus,"progression":progress,
            "historical_evaluation_seconds":prior["evaluation_seconds"],
            "minimum_arm_seconds_screen":max(4*prior["evaluation_seconds"]+30,1.25*max(a["elapsed_seconds"] for a in forensic["arms"].values())),
            "example_arm_budget_at_1200_seconds_remaining":feasible_arm_seconds(1200,prior,forensic),
            "historical_evidence_verified":True,"training_enabled":False,"evaluation_enabled":False,
            "current_runtime_diagnostic_verified":False,"actual_v7_execution_verified":False,
            "activation_workflow_installed_by_audit":False,"independent_external_suite_supplied":False,
            "ready_for_unconditional_training":False,"training_performed":False,"release_ready":False}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("v3","v5","diagnostic","r2"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();print(json.dumps(audit_readiness(a.v3,a.v5,a.diagnostic,a.r2),indent=2,allow_nan=False))
