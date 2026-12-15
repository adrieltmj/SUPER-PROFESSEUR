"""Readiness checks and explicit budget projection for the unified pilot."""
import argparse
from collections import Counter
from decimal import Decimal,InvalidOperation
import json
import math
import re
from pathlib import Path
from .science import digest
from .sapiens_unified import build,grade_one,normalized
from .sapiens_multitask_gpu import configuration,audit_only,read_json,paired
from .sapiens_gpu_training import verify_checkpoint
from .sapiens_preflight import probe

VERSION="qualification-v1"

def skeleton(text):
    # Surface template similarity only, not semantic equivalence.
    return re.sub(r"\d+(?:[.,]\d+)?","<number>",normalized(text))

def corpus_check(rows,original,manifest):
    correct=Counter();totals=Counter();train_shapes=set();eval_shapes=Counter()
    for split,items in rows.items():
        for r in items:
            key=split+"/"+r["source"]
            totals[key]+=1
            correct[key]+=int(grade_one(r,original[r["id"]],r["completion"]))
            o=original[r["id"]]
            shape=(r["language"],skeleton(o.get("question",r["prompt"])))
            if split=="train":train_shapes.add(shape)
            elif shape in train_shapes:eval_shapes[key]+=1
    return {"counts":manifest["counts"],"corpus_sha256":manifest["corpus_sha256"],
            "canonical_targets_checked":sum(totals.values()),"canonical_targets_accepted":sum(correct.values()),
            "all_targets_passed":correct==totals,"by_source":{k:{"total":v,"accepted":correct[k]} for k,v in totals.items()},
            "evaluation_template_overlap":dict(eval_shapes),"overlap_method":"normalized_numeric_masking",
            "semantic_contamination_excluded":False,"external_benchmark_completed":False}

def decimal(value):
    try:x=Decimal(value)
    except (InvalidOperation,TypeError,ValueError):raise ValueError("Invalid budget value")
    if not x.is_finite() or x<0 or x>100000:
        raise ValueError("Budget input outside bounds")
    return x

def budget(config,*,hourly_rate,maximum_cost,train_seconds_per_step,evaluation_seconds_per_case,setup_minutes=15):
    rate,cap,step,case,setup=map(decimal,(hourly_rate,maximum_cost,train_seconds_per_step,evaluation_seconds_per_case,setup_minutes))
    if not rate or not cap or not step or not case:raise ValueError("Positive rate, cap and timings required")
    updates=math.ceil(2016/config["batch"])*config["epochs"]
    cases=2016
    seconds=Decimal(updates)*step+Decimal(cases)*case+setup*60
    estimate=seconds/3600*rate
    buffered=estimate*Decimal("1.25")
    return {"optimizer_steps":updates,"evaluation_cases":cases,"estimated_hours":str((seconds/3600).quantize(Decimal(".001"))),
            "compute_cost_usd":str(estimate.quantize(Decimal(".01"))),"buffered_compute_cost_usd":str(buffered.quantize(Decimal(".01"))),
            "within_declared_cap":buffered<=cap,"declared_cap_usd":str(cap),"hourly_rate_usd":str(rate),
            "assumptions":"operator_supplied_timings_and_rate_25_percent_compute_buffer",
            "storage_network_tax_included":False,"provider_budget_enforced":False}

def inspect(root):
    root=Path(root)
    report=read_json(root/"report.json")
    identity=read_json(root/"run.json")
    config=identity["configuration"]
    if config!=configuration(config["mode"],config["epochs"],config["batch"]):
        raise ValueError("Unknown configuration")
    _,_,manifest=build()
    if report["run"]!=identity or identity["corpus_sha256"]!=manifest["corpus_sha256"]:
        raise ValueError("Run identity mismatch")
    if read_json(root/"baseline.json")!=report["before"] or digest(report["before"])!=identity["before_sha256"]:
        raise ValueError("Baseline mismatch")
    steps=math.ceil(manifest["counts"]["train"]/config["batch"])
    for epoch in range(1,config["epochs"]+1):
        p=root/f"epoch-{epoch:02d}"
        if p.is_symlink() or any((p/n).is_symlink() or not (p/n).is_file() or (p/n).stat().st_size>256*1024**2 for n in ("manifest.json","adapter_config.json","adapter_model.safetensors")):
            raise ValueError("Invalid checkpoint files")
        checkpoint=verify_checkpoint(p,config,identity["corpus_sha256"],identity["environment"])
        if len(checkpoint["losses"])!=epoch*steps or checkpoint["losses"]!=report["losses"][:epoch*steps]:
            raise ValueError("Loss history mismatch")
    if report["optimizer_steps"]!=steps*config["epochs"] or len(report["losses"])!=report["optimizer_steps"]:
        raise ValueError("Step count mismatch")
    quality=paired(report["before"],report["after"])
    if quality!=report["quality"]:raise ValueError("Quality report mismatch")
    return {"checkpoint_integrity_passed":True,"quality":quality,"report_sha256":digest(report),
            "independent_execution_verified":False,"deployment_allowed":False}

def qualify(config,volume=None,*,tokenizer=False,allow_download=False,budget_inputs=None):
    rows,original,manifest=build()
    corpus=corpus_check(rows,original,manifest)
    token_report=audit_only(config,allow_download) if tokenizer else None
    resources=probe(config,volume) if volume is not None else None
    if resources is not None:
        resources["estimates"]["max_optimizer_steps"]=math.ceil(2016/config["batch"])*config["epochs"]
    cost=budget(config,**budget_inputs) if budget_inputs is not None else None
    checks={"canonical_corpus":corpus["all_targets_passed"],
            "tokenizer_audited":token_report is not None and token_report["corpus"]["corpus_sha256"]==corpus["corpus_sha256"],
            "hardware_preflight":resources is not None and resources["preliminary_pass"] and resources["hardware"].get("bf16",False),
            "estimated_compute_within_cap":cost is not None and cost["within_declared_cap"]}
    return {"version":VERSION,"configuration":config,"corpus":corpus,"token_audit":token_report,"resources":resources,
            "budget":cost,"checks":checks,"preliminary_pilot_checks_passed":all(checks.values()),
            "gpu_smoke_test_passed":False,"independent_benchmark_passed":False,"large_scale_training_qualified":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    q=sub.add_parser("check")
    q.add_argument("--mode",choices=("lora","qlora"),default="lora")
    q.add_argument("--epochs",type=int,default=1);q.add_argument("--batch",type=int,default=4)
    q.add_argument("--volume",type=Path);q.add_argument("--tokenizer",action="store_true");q.add_argument("--allow-download",action="store_true")
    q.add_argument("--budget-input",type=Path)
    i=sub.add_parser("inspect");i.add_argument("run",type=Path)
    a=p.parse_args()
    if a.action=="inspect":result=inspect(a.run)
    else:result=qualify(configuration(a.mode,a.epochs,a.batch),a.volume,tokenizer=a.tokenizer,allow_download=a.allow_download,
                        budget_inputs=read_json(a.budget_input,4096) if a.budget_input else None)
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=="__main__":main()
