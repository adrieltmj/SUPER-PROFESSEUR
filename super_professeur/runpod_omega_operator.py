"""Operator-side one-shot G3 GPU evaluation, with provider stop lease.

Requires RUNPOD_API_KEY in the operator's trusted environment. Default is
preflight only. No credential is included in the transferred source archive.
"""
import argparse
from decimal import Decimal
from functools import partial
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import tarfile
import time
import uuid
from .runpod_guard import api,check_pod,start_guarded
from .runpod_operator import POD,ready,send,remote,stop_with_retry,MAX_BUNDLE

LEASE_MINUTES=30
WORK_SECONDS=1440
REPLACEMENT_NAME="SUPER-PROFESSEUR-TRAINING-02"
REPLACEMENT_GPU="NVIDIA RTX A6000"

def check_target(pod,pod_id,minutes):
    if pod.get("id")!=pod_id:
        raise ValueError("Unexpected pod identity")
    if pod_id==POD:
        if pod.get("name")!="SUPER-PROFESSEUR-TRAINING-01":
            raise ValueError("Unexpected original pod name")
        return check_pod(pod,minutes)
    if pod.get("name")!=REPLACEMENT_NAME:
        raise ValueError("Unexpected replacement pod name")
    return check_pod(pod,minutes,gpu_id=REPLACEMENT_GPU,max_rate=Decimal("0.69"),max_compute=Decimal("0.37"))

def bundle(commit):
    if not re.fullmatch("[0-9a-f]{40}",commit):
        raise ValueError("Immutable commit required")
    if subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()!=commit:
        raise ValueError("Checkout must match reviewed commit")
    if subprocess.check_output(["git","status","--porcelain","--untracked-files=no"],text=True).strip():
        raise ValueError("Clean tracked checkout required")
    source=subprocess.check_output(["git","archive","--format=tar.gz",commit,
                                    "super_professeur","pyproject.toml","scripts/runpod_omega_gpu_worker.sh"])
    buffer=io.BytesIO()
    with tarfile.open(fileobj=buffer,mode="w:gz") as z:
        m=tarfile.TarInfo("source.tar.gz");m.size=len(source);m.mode=0o600
        z.addfile(m,io.BytesIO(source))
    data=buffer.getvalue()
    if len(data)>MAX_BUNDLE:
        raise ValueError("Bundle too large")
    return data

def execute(data,out,*,pod_id):
    policy=lambda p,m: check_target(p,pod_id,m)
    policy(api(pod_id),LEASE_MINUTES)
    call=partial(remote,pod_id=pod_id)
    root="/workspace/super-professeur-omega-gpu-"+uuid.uuid4().hex
    until=time.monotonic()+(LEASE_MINUTES-2)*60
    started=False
    try:
        started=True
        lease=start_guarded(pod_id,LEASE_MINUTES,policy=policy)
        print("Native stop lease:",lease["stopAt"],flush=True)
        ready(min(until,time.monotonic()+120),call=call)
        send(data,root,until,call=call)
        duration=min(WORK_SECONDS,int(until-time.monotonic())-45)
        if duration<120:
            raise RuntimeError("Insufficient safe runtime")
        code="import pathlib,subprocess,sys; p=pathlib.Path(sys.argv[1]); f=(p/'worker.log').open('xb'); subprocess.Popen(['bash',str(p/'source/scripts/runpod_omega_gpu_worker.sh'),str(p),sys.argv[2]],stdout=f,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,start_new_session=True); f.close()"
        call(["python","-c",code,root,str(duration)])
        print("Persistent evidence directory:",root,flush=True)
        while time.monotonic()<until:
            status=call(["python","-c","import pathlib,sys; p=pathlib.Path(sys.argv[1]); print(p.read_text().strip() if p.exists() else 'pending')",root+"/exit_code"]).strip()
            if status!="pending":
                if status!="0":
                    raise RuntimeError("Worker failed: "+status+"; evidence retained in "+root)
                raw=call(["cat",root+"/output/report.json"])
                result=json.loads(raw)
                if result.get("device")!="cuda" or result.get("training_performed") is not False or result.get("protocol")!="omega-gpu-384-v1":
                    raise RuntimeError("Invalid GPU evaluation evidence")
                with out.open("x",encoding="utf-8") as f:f.write(raw)
                return result
            time.sleep(5)
        raise RuntimeError("Local deadline exceeded; no retry")
    finally:
        if started:
            stop_with_retry(pod_id)
            print("EXITED verified; compute stopped",flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pod-id",required=True)
    p.add_argument("--commit",required=True)
    p.add_argument("--report",type=Path,required=True)
    p.add_argument("--confirm-paid-start",action="store_true")
    a=p.parse_args()
    if a.report.exists() or not a.report.parent.is_dir():
        p.error("New report file in existing directory required")
    data=bundle(a.commit)
    check_target(api(a.pod_id),a.pod_id,LEASE_MINUTES)
    print("Preflight passed; bundle SHA-256:",hashlib.sha256(data).hexdigest())
    if a.confirm_paid_start:
        execute(data,a.report,pod_id=a.pod_id)
    else:
        print("Preflight only; GPU remains stopped")

if __name__=="__main__":
    main()
