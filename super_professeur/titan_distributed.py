"""Trusted operator fan-out and authenticated collection; no network transport."""
import re
import time
from .science import digest
from .titan_compute import validate_tasks
from .titan_exchange import issue,verify,seal,unseal,MAX_BYTES
from .science import canonical

def keys_valid(keys):
    if not isinstance(keys,dict) or not 1<=len(keys)<=4 or any(not isinstance(k,str) or not re.fullmatch("[A-Za-z0-9_-]{1,40}",k) or not isinstance(v,bytes) or len(v)<32 for k,v in keys.items()):
        raise ValueError("One to four named workers with distinct shared keys required")
    if len(set(keys.values()))!=len(keys):raise ValueError("Worker keys must be distinct")

def distribute(tasks,keys,coordinator_key,*,ttl=900,clock=time.time):
    keys_valid(keys);validate_tasks(tasks)
    if not isinstance(coordinator_key,bytes) or len(coordinator_key)<32 or coordinator_key in keys.values():raise ValueError("Separate coordinator key required")
    names=sorted(keys)
    if len(tasks)>4*len(names):raise ValueError("Maximum four tasks per worker")
    now=int(clock());assignments=[]
    for i,name in enumerate(names):
        ordinals=list(range(i,len(tasks),len(names)))
        if not ordinals:continue
        bundle=issue([tasks[j] for j in ordinals],keys[name],ttl=ttl,clock=lambda:now)
        assignments.append({"worker":name,"ordinals":ordinals,"bundle":bundle})
    body={"task_sha256":[digest(t) for t in tasks],"assignments":assignments}
    return seal("distribution",body,coordinator_key)

def collect(manifest,responses,keys,coordinator_key,*,clock=time.time):
    keys_valid(keys)
    if not isinstance(coordinator_key,bytes) or len(coordinator_key)<32 or coordinator_key in keys.values():raise ValueError("Separate coordinator key required")
    body=unseal(manifest,"distribution",coordinator_key)
    if not isinstance(body,dict) or set(body)!={"task_sha256","assignments"}:raise ValueError("Invalid manifest")
    assignments=body["assignments"]
    hashes=body["task_sha256"]
    if not isinstance(assignments,list) or not 1<=len(assignments)<=4 or not isinstance(hashes,list) or not 1<=len(hashes)<=16:raise ValueError("Invalid distribution dimensions")
    if any(not isinstance(r,dict) or set(r)!={"worker","ordinals","bundle"} or r["worker"] not in keys for r in assignments):raise ValueError("Invalid assignment")
    names=[r["worker"] for r in assignments]
    if len(set(names))!=len(names) or not isinstance(responses,dict) or set(responses)!=set(names):
        raise ValueError("Complete unique worker responses required")
    rows={}
    for r in assignments:
        name=r["worker"];bundle=r["bundle"]
        if len(canonical(responses[name]).encode())>MAX_BYTES:raise ValueError("Response exceeds byte budget")
        results=verify(bundle,responses[name],keys[name],clock=clock)["results"]
        indices=r["ordinals"]
        if not isinstance(indices,list) or len(indices)!=len(results):raise ValueError("Invalid ordinal mapping")
        for i,value in zip(indices,results):
            if type(i) is not int or not 0<=i<len(hashes) or i in rows or value["task_sha256"]!=hashes[i]:
                raise ValueError("Invalid task binding")
            rows[i]=value|{"ordinal":i,"worker":name}
    if set(rows)!=set(range(len(hashes))):raise ValueError("Incomplete coverage")
    data={"manifest_sha256":digest(manifest),"results":[rows[i] for i in range(len(hashes))],
          "all_responses_authenticated":True,"confidential_transport_provided":False,
          "remote_execution_attested":False,"global_replay_prevention":False,"network_used":False}
    return data|{"report_sha256":digest(data)}
