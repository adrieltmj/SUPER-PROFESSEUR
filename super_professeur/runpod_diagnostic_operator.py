"""One explicitly authorized, bounded internal diagnostic session. No training."""
import argparse
import base64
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

from .runpod_g6_operator import POD,ADAPTER,MINUTES,policy
from .runpod_guard import api,start_guarded
from .runpod_operator import MAX_BUNDLE,ready,remote,send,stop_with_retry
from .logos_omega_internal_diagnostic import diagnostic_rows,transport,MODE,CASES
from .logos_omega_foundation import digest
from .logos_omega_gpu_exam import BASE_SHA
from .logos_v3_provider import MANIFEST_SHA,ADAPTER_SHA

def bounds(offset,count):
    if type(offset) is not int or type(count) is not int or offset<0 or count<12 or offset%12 or count%12 or offset+count>CASES:
        raise ValueError("Use complete balanced groups of 12")

def questions_sha(rows):
    return hashlib.sha256(json.dumps(rows,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode("utf-8")).hexdigest()

def bundle(commit):
    if not re.fullmatch("[0-9a-f]{40}",commit):
        raise ValueError("Immutable commit required")
    if subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()!=commit:
        raise ValueError("Checkout must match reviewed commit")
    if subprocess.check_output(["git","status","--porcelain","--untracked-files=no"],text=True).strip():
        raise ValueError("Clean tracked checkout required")
    source=subprocess.check_output(["git","archive","--format=tar.gz",commit,
                                     "super_professeur","scripts/runpod_diagnostic_worker.sh"])
    b=io.BytesIO()
    with tarfile.open(fileobj=b,mode="w:gz") as z:
        m=tarfile.TarInfo("source.tar.gz");m.size=len(source);m.mode=0o600
        z.addfile(m,io.BytesIO(source))
    data=b.getvalue()
    if len(data)>MAX_BUNDLE:raise ValueError("Bundle too large")
    return data

def retrieve(call,path,limit=4*1024*1024):
    size=int(call(["python","-c","import os,sys; print(os.path.getsize(sys.argv[1]))",path]))
    if not 0<size<=limit:raise ValueError("Unexpected result file size")
    out=bytearray()
    for offset in range(0,size,8192):
        code="import base64,sys; f=open(sys.argv[1],'rb'); f.seek(int(sys.argv[2])); print(base64.b64encode(f.read(int(sys.argv[3]))).decode())"
        n=min(8192,size-offset)
        chunk=base64.b64decode(call(["python","-c",code,path,str(offset),str(n)]).strip(),validate=True)
        if len(chunk)!=n:raise ValueError("Incomplete result transfer")
        out.extend(chunk)
    return bytes(out)

def validate_result(report,b,c,rows,offset,count):
    expected={"question_file_sha256":questions_sha(rows),"inference_questions_digest":digest(rows),
              "base_parameter_sha256":BASE_SHA,"adapter_manifest_sha256":MANIFEST_SHA,
              "adapter_parameter_sha256":ADAPTER_SHA,"mode":MODE,"total_cases":CASES,
              "offset":offset,"end":offset+count,"cases":count,
              "base_predictions_sha256":hashlib.sha256(b).hexdigest(),
              "candidate_predictions_sha256":hashlib.sha256(c).hexdigest()}
    if type(report) is not dict or any(report.get(k)!=v for k,v in expected.items()):
        raise ValueError("Diagnostic report commitment mismatch")
    for key in ("training_performed","answer_key_loaded","external_validation","automatic_promotion"):
        if report.get(key) is not False:raise ValueError("Invalid execution declaration")
    ids={r["id"] for r in rows[offset:offset+count]}
    for data in (b,c):
        m=json.loads(data)
        if type(m) is not dict or set(m)!=ids or any(type(v) is not str or len(v)>4096 for v in m.values()):
            raise ValueError("Incomplete diagnostic range")

def execute(data,output,offset,count,*,python="python"):
    bounds(offset,count)
    output=Path(output)
    if output.exists() or not output.parent.is_dir():raise ValueError("New output directory required")
    rows=transport(diagnostic_rows())
    sha=questions_sha(rows)
    policy(api(POD),MINUTES)
    call=partial(remote,pod_id=POD)
    root="/workspace/super-professeur-diagnostic-"+uuid.uuid4().hex
    until=time.monotonic()+(MINUTES-2)*60
    try:
        lease=start_guarded(POD,MINUTES,policy=policy)
        print("Native lease:",lease["stopAt"],flush=True)
        ready(min(until,time.monotonic()+120),call=call)
        send(data,root,until,call=call)
        duration=min(1200,int(until-time.monotonic())-120)
        if duration<120:raise RuntimeError("Insufficient lease remaining")
        launch="import pathlib,subprocess,sys; p=pathlib.Path(sys.argv[1]); f=(p/'worker.log').open('xb'); subprocess.Popen(['bash',str(p/'source/scripts/runpod_diagnostic_worker.sh'),*sys.argv[1:]],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True); f.close()"
        call(["python","-c",launch,root,str(duration),ADAPTER,python,str(offset),str(count),sha])
        print("Persistent evidence:",root,flush=True)
        while time.monotonic()<until:
            status=call(["python","-c","import pathlib,sys; p=pathlib.Path(sys.argv[1]); print(p.read_text().strip() if p.exists() else 'pending')",root+"/exit_code"]).strip()
            if status=="pending":
                time.sleep(5)
                continue
            if status!="0":
                print(call(["tail","-n","25",root+"/worker.log"]),flush=True)
                raise RuntimeError("Diagnostic range failed; retained at "+root)
            raw=retrieve(call,root+"/result/report.json",65536)
            b=retrieve(call,root+"/result/base.json")
            c=retrieve(call,root+"/result/candidate.json")
            validate_result(json.loads(raw),b,c,rows,offset,count)
            output.mkdir(mode=0o700,exist_ok=False)
            for name,value in (("base.json",b),("candidate.json",c),("report.json",raw)):
                with (output/name).open("xb") as f:f.write(value)
            print("Report SHA-256:",hashlib.sha256(raw).hexdigest(),flush=True)
            return root
        raise RuntimeError("Local deadline exceeded; no restart")
    finally:
        stop_with_retry(POD)
        print("EXITED verified",flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--commit",required=True)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--offset",type=int,default=0)
    p.add_argument("--count",type=int,default=12)
    p.add_argument("--python",default="python")
    p.add_argument("--confirm-paid-start",action="store_true")
    a=p.parse_args()
    bounds(a.offset,a.count)
    if a.output.exists() or not a.output.parent.is_dir():p.error("New output directory required")
    data=bundle(a.commit)
    policy(api(POD),MINUTES)
    print("Preflight passed:",a.offset,a.count,"bundle SHA-256:",hashlib.sha256(data).hexdigest())
    if a.confirm_paid_start:
        execute(data,a.output,a.offset,a.count,python=a.python)
    else:print("Preflight only; GPU remains stopped")

if __name__=="__main__":main()
