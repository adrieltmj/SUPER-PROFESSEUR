"""One-shot fresh A40 recovery from the tablet's private restored adapter.

No allocation by default. The paid path creates a NEW ephemeral pod with
a native 30-minute stopAt in the same POST, no queue, no persistent mount.
The retained pod and private archive are never modified. No training.
"""
import argparse
from datetime import datetime, timezone
from decimal import Decimal
from functools import partial
import hashlib
import json
import os
from pathlib import Path
import re
import time
from urllib.request import Request, urlopen
import uuid
import xml.etree.ElementTree as ET

from .runpod_guard import BASE, api, deadline
from .runpod_g6_operator import POD, MINUTES
from .runpod_operator import ready, remote, send, stop_with_retry
from .runpod_diagnostic_operator import read_retry
from .runpod_restored_v3_operator import bundle

PREFIX="SUPER-PROFESSEUR-RESTORE-"
IMAGE="runpod/pytorch:1.0.2-cu1281-torch280-ubuntu2404"
MAX_RATE=Decimal("0.59")


def payload(name, end):
    if not re.fullmatch(PREFIX+"[a-f0-9]{32}",name):
        raise ValueError("Dedicated temporary name required")
    return {"name":name,"image":IMAGE,"disk":50,"cloud":"SECURE",
            "gpu":{"id":"NVIDIA A40","count":1,"minCudaVersion":"12.8"},
            "mounts":{},"ports":[],"startSsh":False,"startJupyter":False,
            "globalNetworking":False,"stopAt":end,
            "env":{"HF_HOME":"/workspace/super-professeur-cache",
                   "HF_HUB_DISABLE_IMPLICIT_TOKEN":"1","HF_HUB_DISABLE_TELEMETRY":"1",
                   "PIP_CACHE_DIR":"/workspace/pip-cache"}}


def verify_created(pod,name,end):
    if pod.get("id")==POD or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}",str(pod.get("id",""))) or pod.get("name")!=name:
        raise ValueError("Unexpected temporary pod identity")
    if pod.get("locked") is not False or pod.get("status") not in ("PROVISIONING","RUNNING"):
        raise ValueError("Temporary pod not startable")
    gpu=pod.get("gpu") or {}
    if gpu.get("id")!="NVIDIA A40" or gpu.get("count")!=1 or pod.get("cloud")!="SECURE":
        raise ValueError("Unexpected GPU allocation")
    if pod.get("mounts") or pod.get("ports"):
        raise ValueError("Unexpected storage mount or exposed port")
    rate=Decimal(str(pod.get("cost")))
    if not rate.is_finite() or not 0<rate<=MAX_RATE:
        raise ValueError("Unexpected hourly rate")
    actual=pod.get("stopAt")
    if not actual:
        raise ValueError("Native stop lease missing")
    lease=datetime.fromisoformat(actual.replace("Z","+00:00"))
    maximum=datetime.fromisoformat(end.replace("Z","+00:00"))
    if not datetime.now(timezone.utc)<lease<=maximum:
        raise ValueError("Native lease exceeds authorization")


def create(body):
    key=os.environ.get("RUNPOD_API_KEY")
    if not key:
        raise RuntimeError("Operator API key required")
    request=Request(BASE.rstrip("/"),method="POST",data=json.dumps(body).encode(),
                    headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"})
    with urlopen(request,timeout=30) as response:
        return json.load(response)


def validate_xml(raw):
    cases=ET.fromstring(raw).findall(".//testcase")
    if len(cases)!=1 or cases[0].get("name")!="test_real_v3_teaching_service_opt_in" or list(cases[0]):
        raise ValueError("Expected one executed passing restored inference test")


def execute(data, report):
    # No retry on an ambiguous creation response. The native lease is sent
    # in the original request; inspect the account by unique name if needed.
    name=PREFIX+uuid.uuid4().hex
    end=deadline(MINUTES)
    until=time.monotonic()+(MINUTES-2)*60
    print("Temporary pod:",name,"native deadline:",end,flush=True)
    pod_id=None
    try:
        created=create(payload(name,end))
        if created.get("name")==name and created.get("id")!=POD and re.fullmatch(r"[A-Za-z0-9_-]{1,100}",str(created.get("id",""))):
            pod_id=created["id"]
        verify_created(created,name,end)
        verify_created(api(pod_id),name,end)
        print("Native lease verified:",pod_id,flush=True)
        call=partial(remote,pod_id=pod_id)
        read=partial(read_retry,call,until=until)
        ready(min(until,time.monotonic()+180),call=read)
        call(["mkdir","-p","/workspace"])
        root="/workspace/super-professeur-g6-"+uuid.uuid4().hex
        send(data,root,until,call=call)
        duration=min(1200,int(until-time.monotonic())-60)
        if duration<120:
            raise RuntimeError("Insufficient lease remaining")
        launch="import pathlib,subprocess,sys; p=pathlib.Path(sys.argv[1]); f=(p/'worker.log').open('xb'); subprocess.Popen(['bash',str(p/'source/scripts/runpod_g6_worker.sh'),sys.argv[1],sys.argv[2],str(p/'adapter'),'python','fresh'],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True); f.close()"
        call(["python","-c",launch,root,str(duration)])
        while time.monotonic()+45<until:
            status=read(["python","-c","import pathlib,sys; p=pathlib.Path(sys.argv[1]); print(p.read_text().strip() if p.exists() else 'pending')",root+"/exit_code"]).strip()
            if status=="pending":
                time.sleep(5)
                continue
            if status!="0":
                print(read(["tail","-n","25",root+"/worker.log"]),flush=True)
                raise RuntimeError("Restored inference failed")
            raw=read(["cat",root+"/result.xml"])
            validate_xml(raw)
            with report.open("x",encoding="utf-8") as f:
                f.write(raw)
            print("RESTORED INFERENCE PASS:",report,flush=True)
            return
        raise RuntimeError("Lease exhausted; no automatic retry")
    finally:
        if pod_id:
            stop_with_retry(pod_id)
            print("Temporary pod EXITED verified:",pod_id,flush=True)
        else:
            print("No confirmed new pod ID; inspect account for",name,
                  "before any retry. Native deadline sent:",end,flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--commit",required=True)
    p.add_argument("--root",type=Path,default=Path.home()/"logos-v3-restored")
    p.add_argument("--report",type=Path,default=Path("logos-fresh-restored-inference.xml"))
    p.add_argument("--confirm-new-paid-pod",action="store_true")
    args=p.parse_args()
    if args.report.exists() or not args.report.parent.is_dir():
        p.error("New report path required")
    data=bundle(args.commit,args.root)
    print("Private bundle:",len(data),"bytes; SHA-256:",hashlib.sha256(data).hexdigest())
    print("Plan: one A40, 50 GB ephemeral disk, no persistent mount, 30 min native lease; pinned public base download")
    if args.confirm_new_paid_pod:
        execute(data,args.report)
    else:
        print("LOCAL PREFLIGHT PASS; no resources created")


if __name__=="__main__":
    main()
