"""Explicit, bounded execution-readiness stages. No GPU provisioning."""
import argparse
import importlib.metadata
import json
import math
from pathlib import Path
from .science import digest
from .sapiens_multitask_gpu import configuration,read_json
from .sapiens_qualification import qualify,budget
from .sapiens_gpu_training import write_json

VERSION="execution-readiness-v1"

def audit_report(config,*,allow_download=False):
    report=qualify(config,tokenizer=True,allow_download=allow_download)
    if not report["checks"]["canonical_corpus"] or not report["checks"]["tokenizer_audited"]:
        raise RuntimeError("Corpus or tokenizer audit failed")
    versions={n:importlib.metadata.version(n) for n in ("transformers","tokenizers","huggingface-hub")}
    data={"version":VERSION,"configuration":config,"corpus":report["corpus"],
          "token_audit":report["token_audit"]["token_audit"],"versions":versions,
          "real_tokenizer_audit_passed":True,"gpu_executed":False,"training_performed":False}
    return {**data,"report_sha256":digest(data)}

def plan(audit,smoke,config,*,hourly_rate,maximum_cost,evaluation_seconds_per_case,setup_minutes="15"):
    # Trusted local reports. This is consistency checking, not remote attestation.
    if not isinstance(audit,dict) or audit.get("version")!=VERSION:
        raise ValueError("Unknown audit")
    if audit.get("report_sha256")!=digest({k:v for k,v in audit.items() if k!="report_sha256"}):
        raise ValueError("Audit checksum mismatch")
    if audit.get("real_tokenizer_audit_passed") is not True or audit["corpus"]["all_targets_passed"] is not True:
        raise ValueError("Audit not passed")
    expected=configuration("lora",1,4)
    if config!=configuration("lora",config["epochs"],4):
        raise ValueError("Only the smoke-tested LoRA batch-4 configuration can be planned")
    if audit["configuration"]!=expected or smoke.get("configuration")!=expected:
        raise ValueError("Audit and smoke configuration mismatch")
    if smoke.get("version")!="gpu-smoke-v1" or smoke.get("gpu_smoke_test_passed") is not True or smoke.get("checkpoint_reload_verified") is not True or smoke.get("adapter_changed") is not True or smoke.get("optimizer_steps")!=1 or smoke.get("examples")!=4:
        raise ValueError("Smoke test not passed")
    if smoke["source_corpus_sha256"]!=audit["corpus"]["corpus_sha256"] or smoke["token_audit"]!=audit["token_audit"]:
        raise ValueError("Corpus or token encoding mismatch")
    if smoke["environment"]["transformers"]!=audit["versions"]["transformers"]:
        raise ValueError("Transformers version mismatch")
    step=smoke["step_seconds"]
    if type(step) not in (int,float) or not math.isfinite(step) or step<=0:
        raise ValueError("Invalid smoke timing")
    projection=budget(config,hourly_rate=hourly_rate,maximum_cost=maximum_cost,train_seconds_per_step=str(step),
                      evaluation_seconds_per_case=evaluation_seconds_per_case,setup_minutes=setup_minutes)
    result={"version":VERSION,"configuration":config,"audit_sha256":audit["report_sha256"],
            "smoke_sha256":digest(smoke),"projection":projection,
            "pilot_plan_within_estimated_compute_budget":projection["within_declared_cap"],
            "evaluation_timing_operator_supplied":True,"representative_training_timing_verified":False,
            "provider_budget_enforced":False,"training_started":False,"independent_benchmark_passed":False}
    return {**result,"report_sha256":digest(result)}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    a=sub.add_parser("audit")
    a.add_argument("--output",type=Path,required=True);a.add_argument("--allow-download",action="store_true")
    q=sub.add_parser("plan")
    q.add_argument("--audit",type=Path,required=True);q.add_argument("--smoke",type=Path,required=True)
    q.add_argument("--output",type=Path,required=True);q.add_argument("--epochs",type=int,default=1)
    q.add_argument("--hourly-rate",required=True);q.add_argument("--maximum-cost",required=True)
    q.add_argument("--evaluation-seconds-per-case",required=True);q.add_argument("--setup-minutes",default="15")
    args=p.parse_args()
    if args.action=="audit":
        result=audit_report(configuration("lora",1,4),allow_download=args.allow_download)
    else:
        result=plan(read_json(args.audit),read_json(args.smoke),configuration("lora",args.epochs,4),
                    hourly_rate=args.hourly_rate,maximum_cost=args.maximum_cost,
                    evaluation_seconds_per_case=args.evaluation_seconds_per_case,setup_minutes=args.setup_minutes)
    write_json(args.output,result)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 1 if args.action=="plan" and not result["pilot_plan_within_estimated_compute_budget"] else 0

if __name__=="__main__":raise SystemExit(main())
