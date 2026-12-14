"""Offline, fail-closed evidence chain for the two approved G5 cycles.

Recompute internal metrics from committed raw outputs; verify parent linkage
and checkpoint files. This does not authenticate an operator or authorize
training, spending or promotion.
"""
import hashlib
import json
import re
from pathlib import Path

from .logos_g5_adaptation_plan import plan, metric_review, PROTOCOL
from .logos_g5_resume import TENSORS, PARAMETERS
from .logos_omega_internal_diagnostic import diagnostic_rows, transport, load_verified_result, score, MODE
from .logos_omega_foundation import digest
from .logos_omega_examiner import read_committed
from .logos_omega_gpu_exam import adapter_manifest, BASE_SHA
from .logos_v3_provider import ADAPTER_SHA, MANIFEST_SHA
from .logos_v3_offline_restore import tensor_digest

# This is the owner-reported original local merged report commitment.
# Actual verification is required from the private files at execution.
ORIGINAL_REPORT_SHA = "6d42fa3e3a5a50c8d6b38f88042f9ed4e285d59e0ebfd2291a0adab526fd1cf9"

def sha_field(value):
    if type(value) is not str or not re.fullmatch(r"[a-f0-9]{64}",value):
        raise ValueError("Missing SHA-256 commitment")
    return value

def verify_checkpoint(path, manifest_sha, adapter_sha):
    path=Path(path)
    files=adapter_manifest(path,sha_field(manifest_sha))
    if {p.name for p in path.iterdir()}!=set(files)|{"manifest.json"}:
        raise ValueError("Unexpected checkpoint files")
    identity=tensor_digest(path/"adapter_model.safetensors")
    if (identity["tensors"],identity["parameters"],identity["serialized_parameter_sha256"])!=(TENSORS,PARAMETERS,sha_field(adapter_sha)):
        raise ValueError("Checkpoint tensor commitment mismatch")
    return identity

def read_evaluation(root, report_sha, manifest_sha, adapter_sha, base_predictions):
    root=Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Invalid evaluation directory")
    r=read_committed(root/"report.json",report_sha)
    rows=transport(diagnostic_rows())
    question_sha=hashlib.sha256(json.dumps(rows,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
    expected={"mode":MODE,"cases":len(rows),"total_cases":len(rows),"offset":0,"end":len(rows),
              "question_file_sha256":question_sha,"inference_questions_digest":digest(rows),
              "base_parameter_sha256":BASE_SHA,"adapter_manifest_sha256":manifest_sha,
              "adapter_parameter_sha256":adapter_sha}
    if type(r) is not dict or any(r.get(k)!=v for k,v in expected.items()):
        raise ValueError("Evaluation identity mismatch")
    if any(r.get(k) is not False for k in ("training_performed","answer_key_loaded","external_validation","automatic_promotion")):
        raise ValueError("Invalid evaluation declarations")
    b=read_committed(root/"base.json",r.get("base_predictions_sha256"))
    a=read_committed(root/"candidate.json",r.get("candidate_predictions_sha256"))
    if b!=base_predictions:
        raise ValueError("Original base predictions not reproduced")
    score(b,a)  # Exact IDs, length limits and valid fixed reference answers.
    return a

def review_chain(original, bundles):
    """Review one or two complete bundles in order; never certify G5."""
    if type(bundles) not in (list,tuple) or not 1<=len(bundles)<=2:
        raise ValueError("Exactly one or two ordered bundles required")
    original_base,v3=load_verified_result(original,ORIGINAL_REPORT_SHA)
    baseline=score(original_base,v3)
    if (baseline["before"],baseline["after"],baseline["lost"],baseline["gained"])!=(26,38,2,14):
        raise ValueError("Historical baseline mismatch")
    curricula=plan()["cycles"]
    parent_sha,parent_manifest,parent_predictions=ADAPTER_SHA,MANIFEST_SHA,v3
    reports=[]
    previous_report_sha=None
    for idx,item in enumerate(bundles,1):
        if type(item) is not dict or set(item)!={"root","training_sha256","evaluation_sha256"}:
            raise ValueError("Invalid bundle reference")
        if reports and not reports[-1]["metrics"]["internal_metrics_pass"]:
            raise ValueError("Cycle 2 blocked by cycle 1 metrics")
        root=Path(item["root"])
        if root.is_symlink() or not root.is_dir():
            raise ValueError("Invalid cycle directory")
        c=curricula[idx-1]
        training_sha=sha_field(item["training_sha256"])
        evaluation_sha=sha_field(item["evaluation_sha256"])
        tr=read_committed(root/"training.json",training_sha)
        expected={"protocol":PROTOCOL,"cycle":idx,"steps":108,
                  "curriculum_sha256":c["curriculum_sha256"],"ordered_manifest_sha256":c["ordered_manifest_sha256"],
                  "parent_adapter_sha256":parent_sha,"parent_manifest_sha256":parent_manifest,
                  "parent_training_sha256":previous_report_sha,
                  "base_before":BASE_SHA,"base_after":BASE_SHA,
                  "trainable_parameters":PARAMETERS,"checkpoint":"adapter-step-108"}
        if type(tr) is not dict or any(tr.get(k)!=v for k,v in expected.items()):
            raise ValueError("Training identity or parent chain mismatch")
        if tr.get("training_performed") is not True or tr.get("restored_identity_verified") is not True or tr.get("automatic_promotion") is not False:
            raise ValueError("Incomplete training or restoration declaration")
        candidate_sha=sha_field(tr.get("adapter_after"))
        candidate_manifest=sha_field(tr.get("manifest_sha256"))
        sha_field(tr.get("preflight_sha256"))
        if candidate_sha in {parent_sha,ADAPTER_SHA}:
            raise ValueError("Adapter weights did not advance")
        checkpoint=verify_checkpoint(root/"adapter-step-108",candidate_manifest,candidate_sha)
        candidate=read_evaluation(root/"evaluation",evaluation_sha,candidate_manifest,candidate_sha,original_base)
        metrics=metric_review(original_base,v3,parent_predictions,candidate,cycle=idx)
        reports.append({"cycle":idx,"training_sha256":training_sha,"evaluation_sha256":evaluation_sha,
                        "parent_adapter_sha256":parent_sha,"candidate_adapter_sha256":candidate_sha,
                        "candidate_manifest_sha256":candidate_manifest,"checkpoint":checkpoint,"metrics":metrics})
        parent_sha,parent_manifest,parent_predictions=candidate_sha,candidate_manifest,candidate
        previous_report_sha=training_sha
    return {"protocol":PROTOCOL,"original_report_sha256":ORIGINAL_REPORT_SHA,"cycles":reports,
            "internal_metrics_pass":all(r["metrics"]["internal_metrics_pass"] for r in reports),
            "two_cycle_evidence_complete":len(reports)==2,
            "operator_authenticity_verified":False,"independent_review_required":True,
            "g5_accepted":False,"external_gate_passed":False,"automatic_promotion":False,
            "training_authorized":False,"gpu_spending_authorized":False}

def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--original",type=Path,required=True)
    p.add_argument("--bundle",nargs=3,action="append",required=True,metavar=("ROOT","TRAINING_SHA","EVALUATION_SHA"))
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    result=review_chain(a.original,[{"root":r,"training_sha256":t,"evaluation_sha256":e} for r,t,e in a.bundle])
    with a.output.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2)
    print(json.dumps({"cycles":len(result["cycles"]),"internal_metrics_pass":result["internal_metrics_pass"],
                      "g5_accepted":False,"training_authorized":False},indent=2))
    if not result["internal_metrics_pass"]:
        raise SystemExit(1)

if __name__=="__main__":
    main()
