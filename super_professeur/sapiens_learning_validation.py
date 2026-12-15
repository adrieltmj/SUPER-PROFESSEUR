"""Verify trusted local CPU smoke artifacts against the canonical corpus."""
import argparse
import json
import math
import re
from pathlib import Path
from .science import digest
from .sapiens_unified import build
from .sapiens_multitask_gpu import configuration,read_json
from .sapiens_gpu_training import verify_checkpoint

def sha(value):
    return isinstance(value,str) and re.fullmatch(r"[0-9a-f]{64}",value) is not None

def inspect_cpu(root):
    root=Path(root)
    r=read_json(root/"smoke.json")
    cfg=configuration("lora",1,4)|{"version":"unified-cpu-smoke-v1","precision":"float32","device":"cpu"}
    rows,_,manifest=build()
    if r["configuration"]!=cfg or r["corpus_sha256"]!=manifest["corpus_sha256"]:
        raise ValueError("CPU smoke identity mismatch")
    if r["version"]!="unified-cpu-smoke-v1" or r["examples"]!=4 or r["optimizer_steps"]!=1:
        raise ValueError("Invalid smoke scope")
    selected={}
    for row in rows["train"]:selected.setdefault(row["source"],row["id"])
    if r["selected_training_ids"]!=list(selected.values()):
        raise ValueError("Unexpected training sample")
    if not all(r.get(k) is True for k in ("base_unchanged","checkpoint_reload_verified","cpu_smoke_test_passed","training_performed")):
        raise ValueError("CPU smoke failed")
    if r.get("gpu_executed") is not False or r.get("full_training_performed") is not False:
        raise ValueError("Incorrect smoke scope")
    if not sha(r["adapter_before_sha256"]) or not sha(r["adapter_after_sha256"]) or r["adapter_before_sha256"]==r["adapter_after_sha256"]:
        raise ValueError("Invalid adapter hashes")
    if type(r["loss"]) not in (int,float) or not math.isfinite(r["loss"]) or r["loss"]<0:
        raise ValueError("Invalid loss")
    if type(r["trainable_parameters"]) is not int or r["trainable_parameters"]<=0:
        raise ValueError("Invalid parameter count")
    p=root/"epoch-01"
    if p.is_symlink() or any((p/n).is_symlink() or not (p/n).is_file() or (p/n).stat().st_size>64*1024**2 for n in ("manifest.json","adapter_config.json","adapter_model.safetensors")):
        raise ValueError("Invalid checkpoint")
    m=read_json(p/"manifest.json")
    verify_checkpoint(p,cfg,m["replay_sha256"],r["environment"])
    if m["losses"]!=[r["loss"]]:raise ValueError("Loss mismatch")
    return {"cpu_smoke_artifacts_consistent":True,"report_sha256":digest(r),"checkpoint_sha256":digest(m),
            "trainable_parameters":r["trainable_parameters"],"loss":r["loss"],
            "independent_execution_verified":False,"gpu_qualified":False,"deployment_allowed":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory",type=Path)
    print(json.dumps(inspect_cpu(p.parse_args().directory),indent=2))
if __name__=="__main__":main()
