"""Opt-in local GPU pilot gate; no provider provisioning or hard billing guarantee."""
import argparse
import json
from pathlib import Path
from .science import digest
from .sapiens_execution import plan
from .sapiens_multitask_gpu import configuration,read_json,run
from .sapiens_preflight import probe
from .sapiens_qualification import inspect

def verify_plan(audit,smoke,proposal):
    cfg=proposal["configuration"]
    if cfg!=configuration("lora",cfg["epochs"],4):
        raise ValueError("Unsupported pilot configuration")
    p=proposal["projection"]
    # Rebuild from original inputs, not from rounded monetary outputs.
    args=proposal["operator_inputs"]
    expected=plan(audit,smoke,cfg,**args)
    if proposal!={**expected,"operator_inputs":args}:
        raise ValueError("Pilot plan mismatch")
    if not p["within_declared_cap"]:raise ValueError("Estimated compute exceeds declared cap")
    return cfg

def prepare(audit,smoke,epochs,inputs):
    cfg=configuration("lora",epochs,4)
    return {**plan(audit,smoke,cfg,**inputs),"operator_inputs":inputs}

def launch(audit,smoke,proposal,root,*,allow_training=False,allow_download=False):
    if allow_training is not True:raise ValueError("Explicit training authorization required")
    cfg=verify_plan(audit,smoke,proposal)
    root=Path(root)
    resources=probe(cfg,root.parent)
    if not resources["preliminary_pass"] or not resources["hardware"].get("bf16"):
        raise RuntimeError("Hardware preflight failed")
    for name in ("torch","transformers","peft"):
        if resources["versions"].get(name)!=smoke["environment"].get(name):
            raise RuntimeError("Training environment differs from smoke test")
    if resources["hardware"].get("gpu")!=smoke["environment"].get("gpu"):
        raise RuntimeError("GPU type differs from smoke test")
    result=run(cfg,root,allow_training=True,allow_download=allow_download)
    return {"proposal_sha256":digest(proposal),"run_validation":inspect(root),
            "internal_gate_passed":result["quality"]["internal_gate_passed"],"provider_budget_enforced":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    for action in ("prepare","launch"):
        q=sub.add_parser(action)
        q.add_argument("--audit",type=Path,required=True);q.add_argument("--smoke",type=Path,required=True)
        q.add_argument("--output",type=Path,required=True)
        if action=="prepare":
            q.add_argument("--inputs",type=Path,required=True);q.add_argument("--epochs",type=int,default=1)
        else:
            q.add_argument("--proposal",type=Path,required=True);q.add_argument("--allow-training",action="store_true");q.add_argument("--allow-download",action="store_true")
    a=p.parse_args()
    audit=read_json(a.audit);smoke=read_json(a.smoke)
    if a.action=="prepare":
        result=prepare(audit,smoke,a.epochs,read_json(a.inputs,4096))
        with a.output.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2,allow_nan=False)
    else:result=launch(audit,smoke,read_json(a.proposal),a.output,allow_training=a.allow_training,allow_download=a.allow_download)
    print(json.dumps(result,indent=2,ensure_ascii=False))
if __name__=="__main__":main()
