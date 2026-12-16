"""Offline R1 candidate evidence replay, never trains or promotes a model."""
import argparse
import hashlib
import json
import math
import struct
from pathlib import Path
from .sapiens_curriculum import digest
from .sapiens_independent import read
from .sapiens_v6_error_audit import tensor_fingerprints
from .sapiens_v6_r1_approval import PLAN_SHA,REPORT_SHA,verified_preflight
from .sapiens_v6_experiment import compare_trials,ARM_SECONDS,TOTAL_SECONDS

def raw_digest(path,reference):
    if not path.is_file() or path.stat().st_size>8_000_000:raise ValueError("Missing or oversized checkpoint")
    raw=path.read_bytes();f=tensor_fingerprints(raw)
    if set(f)!=set(reference) or any(f[k][:2]!=reference[k][:2] for k in f):
        raise ValueError("Checkpoint shape or dtype mismatch")
    size=struct.unpack("<Q",raw[:8])[0];header=json.loads(raw[8:8+size]);data=raw[8+size:]
    h=hashlib.sha256()
    for name in sorted(f):
        shape=header[name]["shape"];start,end=header[name]["data_offsets"]
        h.update(name.encode()+b"\0");h.update(str(tuple(shape)).encode()+b"\0")
        for (v,) in struct.iter_unpack("<f",data[start:end]):
            if not math.isfinite(v):raise ValueError("Nonfinite checkpoint")
        h.update(data[start:end])
    return h.hexdigest()

def verify(root,diagnostic,v3):
    prior=verified_preflight(diagnostic,v3,PLAN_SHA,REPORT_SHA)
    if (root/"aborted.json").exists():raise ValueError("Aborted experiment")
    from .sapiens_v6_r2_approval import execution_identity
    if read(root/"execution-identity.json")!=execution_identity():raise ValueError("R2 execution identity mismatch")
    from .sapiens_v6_error_audit import audit_differences
    actual=read(root/"historical-audit.json")
    expected=prior["source_audit"]
    if audit_differences(expected,actual) or digest(actual)!=digest(expected):raise ValueError("Historical audit changed")
    if read(root/"historical-audit-check.json")!={"expected_sha256":digest(expected),"actual_sha256":digest(actual),"matched":True,"differences":[],"training_performed":False}:
        raise ValueError("Historical audit receipt mismatch")
    if read(root/"runtime-identity-check.json")!={"matched":True,"mismatched_fields":[],"environment_sha256":prior["environment_sha256"],"tokenizer_sha256":prior["tokenizer_sha256"],"base_sha256":prior["base_sha256"],"training_performed":False}:
        raise ValueError("Runtime receipt mismatch")
    budget=read(root/"runtime-budget.json")
    runtime=budget["runtime_seconds"];arm_budget=budget["arm_seconds"]
    if budget["experiment_sha256"]!=PLAN_SHA or type(runtime) is not int or not 60<=runtime<=TOTAL_SECONDS or type(arm_budget) is not int or not 1<=arm_budget<=ARM_SECONDS or 2*arm_budget+30>runtime:
        raise ValueError("Invalid recorded runtime budget")
    if read(root/"preflight-reference.json")!={"preflight_sha256":REPORT_SHA,"experiment_sha256":PLAN_SHA,"training_performed":False}:
        raise ValueError("Wrong preflight reference")
    from .sapiens_v5_qualification import verified_members
    from .sapiens_v6_r1_approval import V3_SHA
    reference=tensor_fingerprints(verified_members(v3,V3_SHA,("adapter.safetensors",))["adapter.safetensors"])
    initial=prior["initial_adapter_sha256"];base=prior["base_sha256"]
    if len(reference)!=120 or any(x[0]!="F32" for x in reference.values()):raise ValueError("Wrong reference precision")
    if raw_digest(root/"baseline.safetensors",reference)!=initial:raise ValueError("Wrong baseline snapshot")
    arms={}
    for name in ("supervised","contrastive"):
        folder=root/name;t=read(folder/"trial.json")
        if t["elapsed_seconds"]>arm_budget or t["environment_sha256"]!=prior["environment_sha256"] or t["tokenizer_sha256"]!=prior["tokenizer_sha256"]:
            raise ValueError("Runtime evidence mismatch")
        c=t["checkpoints"][0]
        if digest([c["development"],c["methods"]])!=prior["baseline_observations_sha256"]:raise ValueError("Baseline mismatch")
        if raw_digest(folder/"checkpoint-000.safetensors",reference)!=initial:raise ValueError("Wrong arm origin")
        for step in t["steps"]:
            if read(folder/f"step-{step['step']:03d}.json")!=step:raise ValueError("Step journal mismatch")
        for check in t["checkpoints"]:
            if read(folder/f"checkpoint-{check['step']:03d}.json")!=check:raise ValueError("Checkpoint journal mismatch")
            snap=folder/f"checkpoint-{check['step']:03d}.safetensors"
            if snap.exists() and raw_digest(snap,reference)!=check["adapter_sha256"]:raise ValueError("Checkpoint bytes mismatch")
        if raw_digest(folder/"adapter.safetensors",reference)!=t["final_adapter_sha256"]:raise ValueError("Final adapter mismatch")
        arms[name]=t
    c=read(root/"comparison.json")
    if c["total_elapsed_seconds"]>runtime:raise ValueError("Runtime cap exceeded")
    replay=compare_trials(arms,base,c["total_elapsed_seconds"],"reinforced")
    if c!=replay:raise ValueError("Comparison replay mismatch")
    for name,r in replay["arms"].items():
        selected=r["retention"]["selected_step"]
        if raw_digest(root/name/f"checkpoint-{selected:03d}.safetensors",reference)!=arms[name]["final_adapter_sha256"]:
            raise ValueError("Selected snapshot mismatch")
    return {"experiment_sha256":PLAN_SHA,"report_sha256":REPORT_SHA,"comparison_sha256":digest(c),
            "verified_tensors_per_snapshot":120,"matched_exposure":c["matched_exposure"],
            "optimizer_steps":{k:len(v["steps"]) for k,v in arms.items()},
            "automatic_promotion":False,"release_ready":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True);p.add_argument("--diagnostic",type=Path,required=True);p.add_argument("--v3",type=Path,required=True)
    a=p.parse_args();r=verify(a.root,a.diagnostic,a.v3)
    with (a.root/"verified-candidate.json").open("x",encoding="utf-8") as f:json.dump(r,f,indent=2)
    print(json.dumps(r,indent=2))

if __name__=="__main__":main()
