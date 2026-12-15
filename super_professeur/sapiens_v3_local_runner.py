"""Operator-controlled offline V3 process. Does not control cloud billing."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from .sapiens_v2_local_runner import preflight


def run(output, minutes, device):
    if type(minutes) is not int or not 1<=minutes<=30:
        raise ValueError("Choose a 1–30 minute local deadline")
    if device not in ("cpu","cuda:0"):
        raise ValueError("Explicit device required")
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
        process=subprocess.run([sys.executable,"-m","super_professeur.sapiens_v3_worker",
                               "--execute","--output",str(output),"--device",device],
                               env=env,timeout=60*minutes,check=False)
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
    args=parser.parse_args()
    result=run(args.output,args.minutes,args.device) if args.execute else preflight(args.output)
    print(json.dumps(result,indent=2))
    return 0 if result.get("ready") or result.get("status")=="completed" else 1


if __name__=="__main__":raise SystemExit(main())
