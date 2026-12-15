"""Authenticated offline job bundles for trusted remote operators."""
import argparse
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import time
from .science import canonical,digest
from .titan_compute import validate_tasks,execute

VERSION="titan-exchange-v1"
MAX_BYTES=2*1024*1024

def seal(kind,body,key):
    if not isinstance(key,bytes) or len(key)<32:
        raise ValueError("Shared key needs at least 32 bytes")
    data={"version":VERSION,"kind":kind,"body":body}
    mac=hmac.new(key,canonical(data).encode(),hashlib.sha256).hexdigest()
    return {**data,"hmac_sha256":mac}

def unseal(envelope,kind,key):
    if not isinstance(envelope,dict) or set(envelope)!={"version","kind","body","hmac_sha256"} or envelope["version"]!=VERSION or envelope["kind"]!=kind or not isinstance(envelope["hmac_sha256"],str):
        raise ValueError("Invalid envelope")
    expected=seal(kind,envelope["body"],key)
    if not hmac.compare_digest(expected["hmac_sha256"],envelope["hmac_sha256"]):
        raise ValueError("Authentication failed")
    return envelope["body"]

def issue(tasks,key,*,ttl=900,clock=time.time):
    validate_tasks(tasks)
    if len(tasks)>4 or type(ttl) is not int or not 60<=ttl<=3600:
        raise ValueError("Maximum four tasks and 60–3600 seconds validity")
    now=int(clock())
    return seal("job",{"id":secrets.token_urlsafe(18),"issued":now,"expires":now+ttl,"tasks":tasks},key)

def check_job(bundle,key,clock):
    body=unseal(bundle,"job",key)
    if not isinstance(body,dict) or set(body)!={"id","issued","expires","tasks"} or not isinstance(body["id"],str) or type(body["issued"]) is not int or type(body["expires"]) is not int:
        raise ValueError("Invalid job body")
    if not 60<=body["expires"]-body["issued"]<=3600 or not body["issued"]<=int(clock())<body["expires"]:
        raise ValueError("Job expired or clock mismatch")
    validate_tasks(body["tasks"])
    if len(body["tasks"])>4:raise ValueError("Too many tasks")
    return body

def run(bundle,key,*,allow_compute=False,clock=time.time):
    if allow_compute is not True:raise ValueError("Explicit compute authorization required")
    job=check_job(bundle,key,clock)
    results=[]
    for i,t in enumerate(job["tasks"]):
        if int(clock())>=job["expires"]:raise ValueError("Job expired")
        results.append({"ordinal":i,"task_sha256":digest(t),**execute(t)})
    finished=int(clock())
    if finished>=job["expires"]:raise ValueError("Job expired before completion")
    return seal("result",{"job_id":job["id"],"job_sha256":digest(bundle),"finished":finished,
                          "results":results,"scientific_claim_verified":False},key)

def verify(bundle,response,key,*,clock=time.time):
    # Responses may be imported after expiry; the signed completion time must be in range.
    job=unseal(bundle,"job",key)
    check_job(bundle,key,lambda:job["issued"])
    value=unseal(response,"result",key)
    if not isinstance(value,dict) or set(value)!={"job_id","job_sha256","finished","results","scientific_claim_verified"}:
        raise ValueError("Invalid result")
    if value["job_id"]!=job["id"] or value["job_sha256"]!=digest(bundle) or type(value["finished"]) is not int or not job["issued"]<=value["finished"]<job["expires"] or value["finished"]>int(clock()):
        raise ValueError("Result not bound to this job")
    results=value["results"]
    if not isinstance(results,list) or len(results)!=len(job["tasks"]):
        raise ValueError("Incomplete response")
    for i,(r,t) in enumerate(zip(results,job["tasks"])):
        if not isinstance(r,dict) or type(r.get("ordinal")) is not int or r["ordinal"]!=i or r.get("task_sha256")!=digest(t) or r.get("status") not in ("success","failed"):
            raise ValueError("Invalid task binding")
        expected={"ordinal","task_sha256","status","result" if r["status"]=="success" else "error_type"}
        if set(r)!=expected:raise ValueError("Invalid result schema")
    return {"job_id":job["id"],"authenticated_shared_key":True,"results":results,
            "independent_execution_verified":False,"scientific_claim_verified":False,
            "automatic_queue_import":False}

def read(path):
    with Path(path).open("rb") as f:raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError("Bundle exceeds size limit")
    return json.loads(raw)

def write(path,value):
    raw=canonical(value).encode()
    if len(raw)>MAX_BYTES:raise ValueError("Bundle exceeds size limit")
    with Path(path).open("xb") as f:f.write(raw)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    i=sub.add_parser("issue");i.add_argument("tasks");i.add_argument("output");i.add_argument("--ttl",type=int,default=900)
    r=sub.add_parser("run");r.add_argument("job");r.add_argument("output");r.add_argument("--allow-compute",action="store_true")
    v=sub.add_parser("verify");v.add_argument("job");v.add_argument("result")
    a=p.parse_args()
    try:
        key=bytes.fromhex(os.environ.get("SP_TITAN_EXCHANGE_KEY",""))
        if a.action=="issue":write(a.output,issue(read(a.tasks),key,ttl=a.ttl))
        elif a.action=="run":write(a.output,run(read(a.job),key,allow_compute=a.allow_compute))
        else:print(json.dumps(verify(read(a.job),read(a.result),key),indent=2))
    except (OSError,ValueError,TypeError,KeyError) as exc:p.exit(2,str(exc)+"\n")

if __name__=="__main__":main()
