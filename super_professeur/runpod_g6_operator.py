"""One-shot G6 inference integration on the retained migration-4 pod.
Requires an operator-side RUNPOD_API_KEY. Never starts without a native lease.
No provisioning, training, dependency downloads or external service exposure.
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
                                    "super_professeur","tests/test_logos_v3_provider.py","pyproject.toml"])
    b=io.BytesIO()
    with tarfile.open(fileobj=b,mode="w:gz") as z:
        m=tarfile.TarInfo("source.tar.gz");m.size=len(source);m.mode=0o600
        z.addfile(m,io.BytesIO(source))
    data=b.getvalue()
    if len(data)>MAX_BUNDLE:
        raise ValueError("Bundle too large")
    return data

def execute(data, report, *, python="python"):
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
        # No shell interpolation of arguments; no dependency installation.
        call([python,"-c","import pytest,fastapi,httpx,torch,transformers,peft,accelerate; assert torch.cuda.is_available()"])
        launcher="""import os,pathlib,subprocess,sys
p=pathlib.Path(sys.argv[1])
env=os.environ.copy()
env.update(HF_HOME='/workspace/super-professeur-cache',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_ENABLE_HF_TRANSFER='0',HF_HUB_DISABLE_IMPLICIT_TOKEN='1',HF_HUB_DISABLE_TELEMETRY='1',LOGOS_V3_G6_CONFIRM='1',LOGOS_V3_G6_ADAPTER=sys.argv[3],PYTHONUNBUFFERED='1')
with (p/'worker.log').open('xb') as f:
    code=subprocess.call(['timeout','--kill-after=10s',sys.argv[2],sys.executable,'-m','pytest','-q','tests/test_logos_v3_provider.py','-k','real_v3_teaching_service_opt_in','--junitxml',str(p/'result.xml')],cwd=p/'source',env=env,stdout=f,stderr=subprocess.STDOUT)
(p/'exit_code.tmp').write_text(str(code))
(p/'exit_code.tmp').replace(p/'exit_code')
"""
        launch="import pathlib,subprocess,sys; p=pathlib.Path(sys.argv[1]); subprocess.Popen([sys.executable,'-c',sys.argv[4],sys.argv[1],sys.argv[2],sys.argv[3]],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)"
        call([python,"-c",launch,root,str(duration),ADAPTER,launcher])
        print("Persistent evidence:",root,flush=True)
        while time.monotonic()<until:
            status=call(["python","-c","import pathlib,sys; p=pathlib.Path(sys.argv[1]); print(p.read_text().strip() if p.exists() else 'pending')",root+"/exit_code"]).strip()
            if status!="pending":
                if status!="0":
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
    p.add_argument("--python",default="python",help="Existing remote interpreter with required dependencies")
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
