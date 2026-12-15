"""Staged V3 CPU experiment. Explicit operation, immutable stage outputs."""
import argparse
import asyncio
import json
import shutil
from pathlib import Path
from .sapiens_training import MODEL,REVISION,RANK,ALPHA,attach,tensor_digest,train
from .sapiens_curriculum_v3 import generate
from .sapiens_v3_preflight import audit,tokenizer_preflight,checked_stage,lineage
from .sapiens_v3_evaluation import collect_state,compare,regrade
from .sapiens_multidisciplinary_training import continue_multidisciplinary
from .sapiens_independent import read,validate_hash
from .sapiens_resources import detect,GIB

META={"model":MODEL,"revision":REVISION,"rank":str(RANK),"alpha":str(ALPHA)}

def write(path,value):
    # Stage directories are fresh; atomic publication avoids half-written JSON.
    temp=path.with_suffix(path.suffix+".tmp")
    with temp.open("x",encoding="utf-8") as f:json.dump(value,f,indent=2,allow_nan=False)
    if path.exists():raise FileExistsError(path)
    temp.rename(path)

def resource_check():
    r=detect();disk=shutil.disk_usage(".").free
    if r.logical_cpus<2 or r.available_ram is None or r.available_ram<4*GIB or disk<4*GIB:
        raise RuntimeError("Insufficient CPU runner resources")
    return {"logical_cpus":r.logical_cpus,"available_ram":r.available_ram,"free_disk":disk}

def restore(cpu,path,report):
    from safetensors import safe_open
    from safetensors.torch import load_file
    for key in ("adapter_after_sha256","base_before_sha256","base_after_sha256"):validate_hash(report[key])
    if report["base_before_sha256"]!=report["base_after_sha256"] or report.get("base_unchanged") is not True:
        raise ValueError("Invalid frozen base evidence")
    if path.stat().st_size>8_000_000:raise ValueError("Adapter file exceeds bound")
    adapters=attach(cpu.model,cpu.torch)
    frozen={n:p for n,p in cpu.model.named_parameters() if not p.requires_grad}
    if tensor_digest(frozen)!=report["base_after_sha256"]:raise ValueError("Frozen base mismatch")
    with safe_open(str(path),framework="pt",device="cpu") as f:
        if f.metadata()!=META:raise ValueError("Adapter metadata mismatch")
    saved=load_file(str(path),device="cpu")
    if set(saved)!=set(adapters) or tensor_digest(saved)!=report["adapter_after_sha256"]:raise ValueError("Saved adapter mismatch")
    with cpu.torch.no_grad():
        for n,p in adapters.items():
            if p.shape!=saved[n].shape or p.dtype!=saved[n].dtype or not cpu.torch.isfinite(saved[n]).all():raise ValueError("Invalid tensor")
            p.copy_(saved[n])
    if tensor_digest(adapters)!=report["adapter_after_sha256"]:raise RuntimeError("Restore failed")
    cpu.model.eval()
    return adapters

def save(path,adapters,report):
    from safetensors.torch import save_file
    if tensor_digest(adapters)!=report["adapter_after_sha256"]:raise ValueError("Unexpected adapter digest")
    tmp=path.with_suffix(".tmp")
    save_file({n:p.detach().cpu().contiguous() for n,p in adapters.items()},str(tmp),metadata=META)
    tmp.rename(path)

def baseline_metadata(initial):
    if initial.get("examples")!=384 or initial.get("optimizer_steps")!=96 or initial.get("weights_changed") is not True:
        raise ValueError("Unexpected V2 baseline")
    return initial

def evaluate_state(cpu,adapters,report,out):
    state=asyncio.run(collect_state(cpu,adapters))
    write(out/"observations.json",state)
    graded=regrade(state,report["adapter_after_sha256"])
    write(out/"graded.json",graded)
    print({k:{"correct":v["correct"],"total":v["total"]} for k,v in graded.items() if "total" in v and "correct" in v},flush=True)

def execute(stage,source,out,allow_download=False):
    from .sapiens_cpu import CPUModel
    if stage not in ("baseline","arithmetic","mixed","evaluate-arithmetic","evaluate-mixed"):raise ValueError("Unknown stage")
    resource=resource_check()
    plan=audit()
    out.mkdir(parents=True,exist_ok=False)
    write(out/"preflight.json",{"resources":resource,"audit":plan})
    cpu=CPUModel(MODEL,REVISION,allow_download)
    write(out/"tokenizer.json",tokenizer_preflight(cpu.tokenizer))
    if stage=="baseline":
        report=baseline_metadata(read(source/"initial.json"))
        adapters=restore(cpu,source/"shared.safetensors",report)
        evaluate_state(cpu,adapters,report,out)
    elif stage=="arithmetic":
        initial=baseline_metadata(read(source/"initial.json"))
        adapters=restore(cpu,source/"shared.safetensors",initial)
        adapters,report=train(cpu,generate()["train"],existing_adapters=adapters,method_weight=.25,curriculum_schedule=True,early_stop=True)
        checked_stage(report,initial["adapter_after_sha256"],initial["base_after_sha256"],(96,144))
        save(out/"adapter.safetensors",adapters,report)
        write(out/"training.json",report)
        write(out/"initial.json",initial)
    elif stage=="mixed":
        initial=baseline_metadata(read(source/"initial.json"))
        arithmetic=read(source/"training.json")
        checked_stage(arithmetic,initial["adapter_after_sha256"],initial["base_after_sha256"],(96,144))
        adapters=restore(cpu,source/"adapter.safetensors",arithmetic)
        adapters,report=continue_multidisciplinary(cpu,adapters)
        hashes=lineage(initial,arithmetic,report)
        save(out/"adapter.safetensors",adapters,report)
        write(out/"training.json",report)
        write(out/"initial.json",initial)
        write(out/"arithmetic.json",arithmetic)
        write(out/"lineage.json",hashes)
    else:
        report=read(source/"training.json")
        adapters=restore(cpu,source/"adapter.safetensors",report)
        evaluate_state(cpu,adapters,report,out)

def finalize(baseline,arithmetic,mixed,output):
    initial=read(mixed/"initial.json")
    ar=read(mixed/"arithmetic.json")
    train_mixed=read(mixed/"training.json")
    hashes=lineage(initial,ar,train_mixed)
    states={"baseline_v2":read(baseline/"observations.json"),
            "v3_arithmetic":read(arithmetic/"observations.json"),
            "v3_final":read(output/"observations.json")}
    result=compare(states,hashes)
    write(output/"comparison.json",result)
    print(json.dumps({"checks":result["checks"],"pilot_thresholds_met":result["pilot_thresholds_met"]},indent=2),flush=True)
    return 0 if result["pilot_thresholds_met"] else 1

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--stage",choices=("baseline","arithmetic","mixed","evaluate-arithmetic","evaluate-mixed","finalize"),required=True)
    p.add_argument("--source",type=Path)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--baseline",type=Path)
    p.add_argument("--arithmetic",type=Path)
    p.add_argument("--allow-download",action="store_true")
    a=p.parse_args()
    if a.stage=="finalize":
        if not all((a.source,a.baseline,a.arithmetic)):p.error("Three evidence directories required")
        return finalize(a.baseline,a.arithmetic,a.source,a.output)
    if not a.source:p.error("Source directory required")
    execute(a.stage,a.source,a.output,a.allow_download)
    return 0

if __name__=="__main__":raise SystemExit(main())
