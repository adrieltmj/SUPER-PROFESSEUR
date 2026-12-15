"""Explicit offline V3 worker with durable adapter snapshots; never deploys."""
import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path

from .sapiens_training import MODEL, REVISION, RANK, ALPHA, evaluate
from .sapiens_curriculum_v3 import generate, validate
from .sapiens_v3_quality import suites, compare
from .sapiens_contrastive_v3 import train
from .sapiens_v3_device import check_device


def atomic_json(path, data):
    path=Path(path)
    tmp=path.with_name(path.name+".tmp")
    with tmp.open("x",encoding="utf-8") as stream:
        json.dump(data,stream,indent=2,allow_nan=False)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(tmp,path)


def save_snapshot(directory, adapters, step, corpus_hash, *, final=False):
    from safetensors.torch import save_file
    directory=Path(directory)
    name="final" if final else f"step-{step:04d}"
    target=directory/name
    if target.exists() or target.is_symlink():
        raise ValueError("Snapshot already exists")
    tmp=directory/(name+".partial")
    tmp.mkdir(exist_ok=False)
    file=tmp/"adapter.safetensors"
    save_file({k:v.detach().cpu().contiguous() for k,v in adapters.items()},
              str(file),metadata={"model":MODEL,"revision":REVISION,"rank":str(RANK),
                                  "alpha":str(ALPHA),"corpus_sha256":corpus_hash})
    with file.open("rb") as stream:
        sha=hashlib.file_digest(stream,"sha256").hexdigest()
        os.fsync(stream.fileno())
    meta={"step":step,"adapter_sha256":sha,"bytes":file.stat().st_size,
          "corpus_sha256":corpus_hash,"final_training_snapshot":final,
          "optimizer_state_saved":False,"resumable_training":False,"qualified":False}
    atomic_json(tmp/"manifest.json",meta)
    os.replace(tmp,target)
    return meta


def worker(output, device, resume=None):
    import torch
    check_device(torch,device)
    splits=generate()
    manifest=validate(splits)
    cases=suites()
    output=Path(output)
    output.mkdir(exist_ok=False)
    snapshots=output/"snapshots"
    snapshots.mkdir()
    continuation=output/"continuation"
    continuation.mkdir()
    atomic_json(output/"corpus.json",manifest)
    def stage(name,**extra):
        atomic_json(output/"status.json",{"phase":name,**extra})
    def eval_all(model, prefix):
        result={}
        for name,rows in cases.items():
            stage(prefix,suite=name,examples=len(rows))
            result[name]=asyncio.run(evaluate(model,rows))
            atomic_json(output/(prefix+"-"+name+".json"),result[name])
        return result
    stage("loading")
    from .sapiens_v3_model import V3Model
    model=V3Model(MODEL,REVISION,allow_download=False)
    model.place_for_evaluation(device)
    before=eval_all(model,"before")
    model.model.to("cpu")
    if device=="cuda:0":torch.cuda.empty_cache()
    stage("training")
    def checkpoint(step,adapters):
        meta=save_snapshot(snapshots,adapters,step,manifest["corpus_sha256"])
        stage("training",last_saved_step=step,adapter_sha256=meta["adapter_sha256"])
    from .sapiens_v3_resume import save as save_resume
    def checkpoint_resume(adapters,optimizer,history,config,initial_sha):
        meta=save_resume(continuation,torch,adapters,optimizer,history,config,initial_sha)
        stage("training",last_resumable_step=meta["step"],resume_manifest_sha256=meta["manifest_sha256"],resume_path=meta["path"])
    adapters,training=train(model,splits["train"],device=device,checkpoint=checkpoint,
                            resume=resume,resume_checkpoint=checkpoint_resume)
    final=save_snapshot(snapshots,adapters,training["optimizer_steps"],
                        manifest["corpus_sha256"],final=True)
    atomic_json(output/"training.json",training)
    stage("training_saved",step=training["optimizer_steps"],adapter_sha256=final["adapter_sha256"])
    after=eval_all(model,"after")
    quality=compare(before,after)
    report={"baseline":"unadapted_pinned_base_not_v2","model":MODEL,"revision":REVISION,
            "corpus":manifest,"training":training,"final_snapshot":final,
            "before":before,"after":after,"quality":quality,"independent_qualification":False,
            "automatic_promotion":False}
    atomic_json(output/"report.json",report)
    passed=quality["development_gate_passed"]
    stage("finished",development_gate_passed=passed)
    return 0 if passed else 1


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute",action="store_true")
    parser.add_argument("--output",required=True,type=Path)
    parser.add_argument("--device",required=True,choices=("cpu","cuda:0"))
    parser.add_argument("--resume",type=Path)
    parser.add_argument("--resume-sha256")
    args=parser.parse_args()
    if bool(args.resume)!=bool(args.resume_sha256):parser.error("Both resume path and trusted manifest pin required")
    if not args.execute:parser.error("Explicit authorization required")
    if os.environ.get("HF_HUB_OFFLINE")!="1" or os.environ.get("TRANSFORMERS_OFFLINE")!="1":
        parser.error("Use the offline bounded launcher")
    return worker(args.output,args.device,(args.resume,args.resume_sha256) if args.resume else None)


if __name__=="__main__":raise SystemExit(main())
