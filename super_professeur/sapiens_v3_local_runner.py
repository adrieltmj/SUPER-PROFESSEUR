"""Operator-controlled offline V3 process. Does not control cloud billing."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from .sapiens_v2_local_runner import preflight


def run(output, minutes, device, resume=None):
    if type(minutes) is not int or not 1<=minutes<=30:
        raise ValueError("Choose a 1–30 minute local deadline")
    if device not in ("cpu","cuda:0"):
        raise ValueError("Explicit device required")
    if resume is not None and (not isinstance(resume,tuple) or len(resume)!=2):
        raise ValueError("Resume requires path and manifest pin")
    output=Path(output)
    checks=preflight(output)
    result={"preflight":checks,"device":device,"deadline_minutes":minutes,
            "cloud_stop_guaranteed":False,"independent_qualification":False,
            "automatic_promotion":False}
    if not checks["ready"]:
        return {**result,"status":"blocked"}
    env=dict(os.environ,HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",
             HF_HUB_DISABLE_TELEMETRY="1",HF_HUB_DISABLE_IMPLICIT_TOKEN="1",
             OMP_NUM_THREADS="2",MKL_NUM_THREADS="2")
    try:
        command=[sys.executable,"-m","super_professeur.sapiens_v3_worker",
                 "--execute","--output",str(output),"--device",device]
        if resume is not None:
            command.extend(["--resume",str(resume[0]),"--resume-sha256",resume[1]])
        process=subprocess.run(command,env=env,timeout=60*minutes,check=False)
    except subprocess.TimeoutExpired:
        return {**result,"status":"timeout"}
    except OSError as exc:
        return {**result,"status":"launch_error","error_type":type(exc).__name__}
    return {**result,"status":"completed" if process.returncode==0 else "failed",
            "returncode":process.returncode}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",required=True,type=Path)
    parser.add_argument("--device",required=True,choices=("cpu","cuda:0"))
    parser.add_argument("--minutes",type=int,default=15)
    parser.add_argument("--execute",action="store_true")
    parser.add_argument("--resume",type=Path)
    parser.add_argument("--resume-sha256")
    args=parser.parse_args()
    if bool(args.resume)!=bool(args.resume_sha256):parser.error("Both resume path and trusted manifest pin required")
    result=run(args.output,args.minutes,args.device,(args.resume,args.resume_sha256) if args.resume else None) if args.execute else preflight(args.output)
    print(json.dumps(result,indent=2))
    return 0 if result.get("ready") or result.get("status")=="completed" else 1


if __name__=="__main__":raise SystemExit(main())
