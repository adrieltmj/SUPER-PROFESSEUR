"""One-shot G6 inference integration on the retained migration-4 pod.
Requires an operator-side RUNPOD_API_KEY. Never starts without a native lease.
No provisioning, training, model downloads or external service exposure.
"""
import argparse
from functools import partial
import hashlib
import io
from pathlib import Path
import re
import subprocess
import tarfile
import time
import uuid

from .runpod_guard import api, check_pod, start_guarded
from .runpod_operator import MAX_BUNDLE, ready, remote, send, stop_with_retry

POD="a190vb4759nzy9"
NAME="SUPER-PROFESSEUR-TRAINING-01-migration-4"
ADAPTER="/workspace/super-professeur-omega-lora-api-03/output/adapter-step-144"
MINUTES=30

def policy(pod, minutes):
    if pod.get("id") != POD or pod.get("name") != NAME:
        raise ValueError("Unexpected retained pod")
    mount=(pod.get("mounts") or {}).get("persistent") or {}
    if mount.get("path") != "/workspace" or mount.get("size") != 100:
        raise ValueError("Unexpected retained storage")
    check_pod(pod, minutes)

def bundle(commit):
    if not re.fullmatch("[0-9a-f]{40}",commit):
        raise ValueError("Immutable commit required")
    if subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()!=commit:
        raise ValueError("Checkout must match reviewed commit")
    if subprocess.check_output(["git","status","--porcelain","--untracked-files=no"],text=True).strip():
        raise ValueError("Clean tracked checkout required")
    source=subprocess.check_output(["git","archive","--format=tar.gz",commit,
                                    "super_professeur","tests/test_logos_v3_provider.py","pyproject.toml","scripts/runpod_g6_worker.sh"])
    b=io.BytesIO()
    with tarfile.open(fileobj=b,mode="w:gz") as z:
        m=tarfile.TarInfo("source.tar.gz");m.size=len(source);m.mode=0o600
        z.addfile(m,io.BytesIO(source))
    data=b.getvalue()
    if len(data)>MAX_BUNDLE:
        raise ValueError("Bundle too large")
    return data

def execute(data, report, *, python="python", restored=False):
    policy(api(POD),MINUTES)
    call=partial(remote,pod_id=POD)
    root="/workspace/super-professeur-g6-"+uuid.uuid4().hex
    until=time.monotonic()+(MINUTES-2)*60
    try:
        lease=start_guarded(POD,MINUTES,policy=policy)
        print("Native lease:",lease["stopAt"],flush=True)
        ready(min(until,time.monotonic()+120),call=call)
        send(data,root,until,call=call)
        duration=min(1200,int(until-time.monotonic())-45)
        if duration<120:
            raise RuntimeError("Insufficient lease remaining")
        # All imports and dependency preparation run inside the bounded worker.
        launch="import pathlib,subprocess,sys; p=pathlib.Path(sys.argv[1]); f=(p/'worker.log').open('xb'); subprocess.Popen(['bash',str(p/'source/scripts/runpod_g6_worker.sh'),sys.argv[1],sys.argv[2],sys.argv[3],sys.argv[4]],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True); f.close()"
        call(["python","-c",launch,root,str(duration),root+"/adapter" if restored else ADAPTER,python])
        print("Persistent evidence:",root,flush=True)
        while time.monotonic()<until:
            status=call(["python","-c","import pathlib,sys; p=pathlib.Path(sys.argv[1]); print(p.read_text().strip() if p.exists() else 'pending')",root+"/exit_code"]).strip()
            if status!="pending":
                if status!="0":
                    # Report bounded diagnostics before the pod is stopped.
                    try:
                        print(call(["tail","-n","35",root+"/worker.log"]),flush=True)
                    except Exception:
                        print("Could not read worker log; retained on persistent storage",flush=True)
                    raise RuntimeError("G6 test failed: "+status+"; evidence retained at "+root)
                raw=call(["cat",root+"/result.xml"])
                import xml.etree.ElementTree as ET
                cases=ET.fromstring(raw).findall(".//testcase")
                if len(cases)!=1 or cases[0].get("name")!="test_real_v3_teaching_service_opt_in" or list(cases[0]):
                    raise RuntimeError("Expected exactly one executed passing integration test")
                with report.open("x",encoding="utf-8") as f:f.write(raw)
                return root
            time.sleep(5)
        raise RuntimeError("G6 deadline exceeded; no restart")
    finally:
        stop_with_retry(POD)
        print("EXITED verified",flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--commit",required=True)
    p.add_argument("--report",required=True,type=Path)
    p.add_argument("--python",default="python",help="Existing remote Python interpreter with CUDA PyTorch")
    p.add_argument("--confirm-paid-start",action="store_true")
    a=p.parse_args()
    if a.report.exists() or not a.report.parent.is_dir():
        p.error("New report file in existing directory required")
    data=bundle(a.commit)
    policy(api(POD),MINUTES)
    print("Preflight passed; bundle SHA-256:",hashlib.sha256(data).hexdigest())
    if a.confirm_paid_start:
        execute(data,a.report,python=a.python)
    else:
        print("Preflight only; GPU remains stopped")

if __name__=="__main__":
    main()
