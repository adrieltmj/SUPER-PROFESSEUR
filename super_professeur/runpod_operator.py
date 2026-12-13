"""One-shot, operator-side CUDA pilot on the dedicated stopped A40.

No GitHub credentials or RunPod API key are transferred into the Pod.
The operator must be authenticated locally and explicitly authorize paid use.
"""
import argparse
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile
import time
import uuid
import zipfile
from urllib.error import HTTPError
from urllib.request import Request,urlopen
from .runpod_guard import BASE,api,check_pod,start_guarded,stop_verified

POD="zhie71fzvyx41l"
PARENT_ZIP_SHA="d20fec96ca6c825184fe4ea98aa05e954fa8ce419b923db95f92664e34b52f9a"
MAX_BUNDLE=12*1024*1024
LEASE_MINUTES=20
WORK_SECONDS=720
CHUNK=300000

def bundle(commit,parent_zip):
    if not re.fullmatch("[0-9a-f]{40}",commit):
        raise ValueError("Exact reviewed commit required")
    if subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()!=commit:
        raise ValueError("Checkout must match reviewed commit")
    if subprocess.check_output(["git","status","--porcelain","--untracked-files=no"],text=True).strip():
        raise ValueError("Tracked checkout must be clean")
    parent=Path(parent_zip)
    if parent.stat().st_size>MAX_BUNDLE:
        raise ValueError("Oversized parent archive")
    previous=parent.read_bytes()
    if hashlib.sha256(previous).hexdigest()!=PARENT_ZIP_SHA:
        raise ValueError("V3 archive digest mismatch")
    with zipfile.ZipFile(io.BytesIO(previous)) as z:
        if set(z.namelist())!={"report.json","experimental_adapter.safetensors","training.json"}:
            raise ValueError("Unexpected V3 archive members")
        if sum(i.file_size for i in z.infolist())>MAX_BUNDLE:
            raise ValueError("Expanded parent archive too large")
        parent_files={f"parent/{name}":z.read(name) for name in z.namelist()}
    source=subprocess.check_output(["git","archive","--format=tar.gz",commit,
                                    "super_professeur","tests","pyproject.toml","scripts/runpod_v5_worker.sh"])
    files={"source.tar.gz":source,**parent_files}
    buffer=io.BytesIO()
    with tarfile.open(fileobj=buffer,mode="w:gz") as archive:
        for name,data in files.items():
            member=tarfile.TarInfo(name)
            member.size=len(data)
            member.mode=0o600
            archive.addfile(member,io.BytesIO(data))
    result=buffer.getvalue()
    if len(result)>MAX_BUNDLE:
        raise ValueError("Oversized pilot bundle")
    return result

def remote(command, *, pod_id=POD):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}",pod_id):
        raise ValueError("Invalid pod id")
    key=os.environ.get("RUNPOD_API_KEY")
    if not key:
        raise RuntimeError("Operator API key required")
    req=Request(BASE+pod_id+"/exec",method="POST",
                data=json.dumps({"command":command,"timeoutSeconds":20}).encode(),
                headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"})
    with urlopen(req,timeout=30) as response:
        result=json.load(response)
    if result["timedOut"] or result["truncated"] or result["exitCode"]!=0:
        raise RuntimeError("Remote command unsuccessful; inspect persistent workspace")
    return result["stdout"]

def ready(until, *, call=None):
    call=call or remote
    while time.monotonic()<until:
        try:
            call(["python","-c","print('ready')"])
            return
        except HTTPError as exc:
            if exc.code not in (409,503,429):
                raise
            time.sleep(3)
    raise RuntimeError("Pod startup exceeded local deadline")

def send(data,root,until, *, call=None):
    call=call or remote
    call(["mkdir","-m","700",root])
    for start in range(0,len(data),CHUNK):
        if time.monotonic()>=until:
            raise RuntimeError("Transfer deadline exceeded")
        payload=base64.b64encode(data[start:start+CHUNK]).decode("ascii")
        args=[payload[i:i+3000] for i in range(0,len(payload),3000)]
        # No shell interpolation. Each offset is written only once.
        code="import base64,sys; f=open(sys.argv[1],'ab'); assert f.tell()==int(sys.argv[2]); f.write(base64.b64decode(''.join(sys.argv[3:]),validate=True)); f.close()"
        call(["python","-c",code,root+"/bundle.tar.gz",str(start),*args])
    digest=hashlib.sha256(data).hexdigest()
    code="import hashlib,pathlib,sys,tarfile; p=pathlib.Path(sys.argv[1]); f=p/'bundle.tar.gz'; assert hashlib.sha256(f.read_bytes()).hexdigest()==sys.argv[2]; tarfile.open(f).extractall(p,filter='data'); (p/'source').mkdir(); tarfile.open(p/'source.tar.gz').extractall(p/'source',filter='data')"
    call(["python","-c",code,root,digest])

def stop_with_retry(pod_id=POD):
    last=None
    until=time.monotonic()+60
    while time.monotonic()<until:
        try:
            return stop_verified(pod_id)
        except Exception as exc:
            last=exc
            time.sleep(3)
    raise RuntimeError("STOP NOT VERIFIED: check RunPod immediately; native lease remains fallback") from last

def execute(data,out):
    check_pod(api(POD),LEASE_MINUTES)
    root="/workspace/super-professeur-v5-"+uuid.uuid4().hex
    until=time.monotonic()+(LEASE_MINUTES-2)*60
    started=False
    try:
        # Dedicated pod: no other operator may start it during this operation.
        started=True
        lease=start_guarded(POD,LEASE_MINUTES)
        print("Provider stop lease:",lease["stopAt"],flush=True)
        ready(min(until,time.monotonic()+120))
        send(data,root,until)
        remaining=int(until-time.monotonic())-30
        if remaining<120:
            raise RuntimeError("Insufficient safe time remaining")
        duration=min(WORK_SECONDS,remaining)
        # Detached once only; no retry if launch result is ambiguous.
        code="import pathlib,subprocess,sys; p=pathlib.Path(sys.argv[1]); f=(p/'worker.log').open('xb'); subprocess.Popen(['bash',str(p/'source/scripts/runpod_v5_worker.sh'),str(p),sys.argv[2]],stdout=f,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,start_new_session=True); f.close()"
        remote(["python","-c",code,root,str(duration)])
        print("Persistent run:",root,flush=True)
        while time.monotonic()<until:
            status=remote(["python","-c","import pathlib,sys; p=pathlib.Path(sys.argv[1]); print(p.read_text().strip() if p.exists() else 'pending')",root+"/exit_code"]).strip()
            if status!="pending":
                if status!="0":
                    raise RuntimeError("CUDA pilot failed: "+status+"; log retained at "+root)
                report=remote(["cat",root+"/output/report.json"])
                parsed=json.loads(report)
                if parsed.get("device")!="cuda":
                    raise RuntimeError("CUDA report identity mismatch")
                with out.open("x",encoding="utf-8") as f:
                    f.write(report)
                return parsed
            time.sleep(5)
        raise RuntimeError("Local pilot deadline exceeded; no restart")
    finally:
        if started:
            stop_with_retry()
            print("EXITED verified; compute stopped",flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--commit",required=True)
    p.add_argument("--parent-zip",type=Path,required=True)
    p.add_argument("--report",type=Path,required=True)
    p.add_argument("--confirm-paid-start",action="store_true")
    a=p.parse_args()
    if a.report.exists() or not a.report.parent.is_dir():
        p.error("New report file in an existing directory required")
    data=bundle(a.commit,a.parent_zip)
    check_pod(api(POD),LEASE_MINUTES)
    print("Preflight passed; bundle bytes:",len(data))
    if not a.confirm_paid_start:
        print("Dry run only; GPU remains stopped")
        return
    execute(data,a.report)

if __name__=="__main__":
    main()
