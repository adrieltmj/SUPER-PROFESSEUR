"""V7 stage 09: replay archived journals and real tensor bytes without training."""
import argparse
import json
import math
from pathlib import Path
from .sapiens_curriculum import digest
from .sapiens_independent import read
from .sapiens_v6_r1_approval import verified_preflight,PLAN_SHA,REPORT_SHA,V3_SHA
from .sapiens_v5_qualification import verified_members
from .sapiens_v6_error_audit import tensor_fingerprints,audit_differences
from .sapiens_v7_audit import analyze_archive
from .sapiens_v7_exploration import plan,POLICIES
from .sapiens_v7_consolidation import verify_snapshot
from .sapiens_v7_runner import replay,assert_matched_prefix
from .sapiens_v7_approval import execution_identity

def verify(root,v3,diagnostic,r2,*,expected_identity=None):
    if (root/"aborted.json").exists():raise ValueError("Aborted trial")
    prior=verified_preflight(diagnostic,v3,PLAN_SHA,REPORT_SHA)
    # Offline mode requires an independently supplied Actions identity, never
    # inferred from the candidate's own receipt. Live mode remains unchanged.
    if expected_identity is None:expected_identity=execution_identity()
    from .sapiens_v7_approval import BRANCH
    from .sapiens_independent import validate_hash
    if not isinstance(expected_identity,dict) or set(expected_identity)!={"run_id","commit_sha","run_attempt","branch","plan_sha256","automatic_promotion"}:
        raise ValueError("Incomplete expected identity")
    sha=expected_identity["commit_sha"]
    if (not isinstance(sha,str) or len(sha)!=40 or any(c not in "0123456789abcdef" for c in sha)
        or type(expected_identity["run_id"]) is not int or expected_identity["run_id"]<=0
        or type(expected_identity["run_attempt"]) is not int or expected_identity["run_attempt"]!=1
        or expected_identity["branch"]!=BRANCH or expected_identity["plan_sha256"]!=digest(plan())
        or expected_identity["automatic_promotion"] is not False):
        raise ValueError("Invalid expected execution identity")
    if read(root/"execution-identity.json")!=expected_identity:raise ValueError("Execution identity mismatch")
    if read(root/"historical-r2.json")!=analyze_archive(r2,v3,diagnostic):raise ValueError("R2 audit mismatch")
    historical=read(root/"historical-audit.json")
    expected=prior["source_audit"]
    if audit_differences(expected,historical) or digest(expected)!=digest(historical):raise ValueError("Historical replay mismatch")
    if read(root/"historical-audit-check.json")!={"expected_sha256":digest(expected),"actual_sha256":digest(historical),"matched":True,"differences":[],"training_performed":False}:
        raise ValueError("Historical receipt mismatch")
    runtime_receipt={k:prior[k] for k in ("environment_sha256","tokenizer_sha256","base_sha256","source_hashes","tokenizer")}
    runtime_receipt["matched"]=True
    if read(root/"runtime-identity-check.json")!=runtime_receipt:raise ValueError("Runtime identity receipt mismatch")
    ref=tensor_fingerprints(verified_members(v3,V3_SHA,("adapter.safetensors",))["adapter.safetensors"])
    if len(ref)!=120:raise ValueError("Invalid reference")
    verify_snapshot(root/"baseline.safetensors",ref,prior["initial_adapter_sha256"])
    budget=read(root/"runtime-budget.json");runtime=budget["runtime_seconds"];arm=budget["arm_seconds"]
    if budget["plan_sha256"]!=digest(plan()) or type(runtime) is not int or not 360<=runtime<=1380 or type(arm) is not int or not 1<=arm<=840 or 2*arm+30>runtime:raise ValueError("Invalid budget")
    c=read(root/"comparison.json");results={};reports={}
    if set(c["arms"])!=set(POLICIES):raise ValueError("Missing policy")
    for policy in POLICIES:
        folder=root/policy;t=read(folder/"trial.json")
        if t["policy"]!=policy:raise ValueError("Wrong policy")
        for s in t["steps"]:
            if read(folder/f"step-{s['optimization']['step']:03d}.json")!=s:raise ValueError("Step journal mismatch")
        for ck in t["checkpoints"]:
            if read(folder/f"checkpoint-{ck['step']:03d}.json")!=ck:raise ValueError("Checkpoint journal mismatch")
        elapsed=c["arms"][policy]["elapsed_seconds"]
        if type(elapsed) not in (int,float) or not math.isfinite(elapsed) or not 0<elapsed<=arm:raise ValueError("Arm duration mismatch")
        trial_elapsed=t["elapsed_seconds"]
        if type(trial_elapsed) not in (int,float) or not math.isfinite(trial_elapsed) or not 0<trial_elapsed<=elapsed:
            raise ValueError("Trial duration mismatch")
        reports[policy]=t
        results[policy]={**replay(folder,t,prior,ref),"elapsed_seconds":elapsed}
    assert_matched_prefix(reports)
    total=c["elapsed_seconds"]
    if type(total) not in (int,float) or not math.isfinite(total) or not sum(r["elapsed_seconds"] for r in results.values())<=total<=runtime:raise ValueError("Total budget mismatch")
    expected={"arms":results,"matched_exposure":True,"matched_first_block":True,"total_updates":48,"elapsed_seconds":total,"causal_superiority_verified":False,"automatic_promotion":False,"release_ready":False}
    if c!=expected:raise ValueError("Comparison mismatch")
    return {"comparison_sha256":digest(c),"verified_tensors_per_snapshot":120,"verified_snapshots":11,
            "optimizer_steps":48,"matched_exposure":True,"matched_first_block":True,"release_ready":False,"automatic_promotion":False}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("root","v3","diagnostic","r2"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();r=verify(a.root,a.v3,a.diagnostic,a.r2)
    with (a.root/"verified-candidate.json").open("x",encoding="utf-8") as f:json.dump(r,f,indent=2)
    print(json.dumps(r,indent=2))
