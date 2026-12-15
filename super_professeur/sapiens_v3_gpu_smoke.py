"""Bounded physical CUDA smoke test of the pinned V3 model, not qualification.

No provisioning, downloads, promotion, or billing control. Run only on an
already authorized GPU with an independent provider-side stop deadline.
"""
import argparse
import asyncio
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time

from .sapiens_training import MODEL, REVISION, BATCH, evaluate
from .sapiens_curriculum_v3 import generate, validate
from .sapiens_contrastive_v3 import train
from .sapiens_v3_device import check_device
from .sapiens_v3_worker import atomic_json
from .sapiens_v2_local_runner import preflight

STEPS=4
MINUTES=5
DEVICE="cuda:0"


def assess(training, evaluation, peak_allocated, total_memory):
    history=training.get("history",[])
    checks={
        "cuda_training":training.get("device")==DEVICE,
        "bounded_steps":training.get("optimizer_steps")==STEPS and
                        training.get("examples_processed")==STEPS*BATCH and len(history)==STEPS,
        "frozen_base":training.get("base_unchanged") is True and
                      training.get("base_before_sha256")==training.get("base_after_sha256"),
        "updated_adapter":training.get("weights_changed") is True and
                          training.get("adapter_before_sha256")!=training.get("adapter_after_sha256"),
        "finite_losses":bool(history) and all(
            isinstance(x,dict) and set(x)=={"loss","sft","contrast"} and
            all(type(v) in (int,float) and math.isfinite(v) and v>=0 for v in x.values())
            for x in history),
        "inference_completed":evaluation.get("total")==4 and evaluation.get("completed")==4,
        "memory_measured":type(peak_allocated) is int and type(total_memory) is int and
                          0<peak_allocated<=total_memory,
    }
    return {"checks":checks,"smoke_passed":all(checks.values()),
            "full_training_performed":False,"independent_qualification":False,
            "automatic_promotion":False}


def worker(output):
    import torch
    check_device(torch,DEVICE)
    output=Path(output)
    output.mkdir(exist_ok=False)
    def stage(phase):
        atomic_json(output/"status.json",{"phase":phase})
    stage("loading")
    splits=generate()
    manifest=validate(splits)
    from .sapiens_v3_model import V3Model
    free,total=torch.cuda.mem_get_info(0)
    torch.cuda.reset_peak_memory_stats(0)
    start=time.monotonic()
    model=V3Model(MODEL,REVISION,allow_download=False)
    load_seconds=time.monotonic()-start
    stage("training")
    start=time.monotonic()
    adapters,training=train(model,splits["train"],device=DEVICE,max_steps=STEPS)
    torch.cuda.synchronize(0)
    train_seconds=time.monotonic()-start
    if not adapters or any(str(p.device)!=DEVICE for p in adapters.values()):
        raise RuntimeError("Trainable parameters not on requested GPU")
    atomic_json(output/"training.json",training)
    stage("inference")
    # One complete contrast pair per language. Not a quality benchmark.
    rows=[row for lang in ("en","fr")
          for row in [r for r in splits["validation"] if r["language"]==lang][:2]]
    start=time.monotonic()
    result=asyncio.run(evaluate(model,rows))
    torch.cuda.synchronize(0)
    inference_seconds=time.monotonic()-start
    peak=int(torch.cuda.max_memory_allocated(0))
    reserved=int(torch.cuda.max_memory_reserved(0))
    quality=assess(training,result,peak,int(total))
    report={"model":MODEL,"revision":REVISION,"corpus_sha256":manifest["corpus_sha256"],
            "gpu":torch.cuda.get_device_name(0),"torch":str(torch.__version__),
            "cuda":str(torch.version.cuda),"initial_free_bytes":int(free),
            "total_memory_bytes":int(total),"peak_allocated_bytes":peak,
            "peak_reserved_bytes":reserved,"model_load_seconds":load_seconds,
            "training_phase_seconds":train_seconds,
            "inference_four_cases_seconds":inference_seconds,
            "training":training,"inference":result,**quality,
            "scope":"four optimization steps; not an estimate of full epoch or deployment quality",
            "cloud_stop_guaranteed":False}
    atomic_json(output/"report.json",report)
    stage("finished")
    return 0 if quality["smoke_passed"] else 1


def run(output):
    checks=preflight(output)
    result={"preflight":checks,"deadline_minutes":MINUTES,
            "cloud_stop_guaranteed":False,"automatic_promotion":False}
    if not checks["ready"]:return {**result,"status":"blocked"}
    env=dict(os.environ,HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",
             HF_HUB_DISABLE_TELEMETRY="1",HF_HUB_DISABLE_IMPLICIT_TOKEN="1",
             OMP_NUM_THREADS="2",MKL_NUM_THREADS="2")
    try:
        process=subprocess.run([sys.executable,"-m","super_professeur.sapiens_v3_gpu_smoke",
            "--worker","--output",str(output)],env=env,timeout=60*MINUTES,check=False)
    except subprocess.TimeoutExpired:return {**result,"status":"timeout"}
    except OSError as exc:return {**result,"status":"launch_error","error_type":type(exc).__name__}
    return {**result,"status":"completed" if process.returncode==0 else "failed",
            "returncode":process.returncode}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",required=True,type=Path)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--execute",action="store_true")
    mode.add_argument("--worker",action="store_true",help=argparse.SUPPRESS)
    args=parser.parse_args()
    if args.worker:
        if os.environ.get("HF_HUB_OFFLINE")!="1" or os.environ.get("TRANSFORMERS_OFFLINE")!="1":
            parser.error("Offline bounded launcher required")
        return worker(args.output)
    result=run(args.output) if args.execute else preflight(args.output)
    print(json.dumps(result,indent=2))
    return 0 if result.get("ready") or result.get("status")=="completed" else 1


if __name__=="__main__":raise SystemExit(main())
