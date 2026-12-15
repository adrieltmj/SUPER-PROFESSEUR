"""Local operator-only resumable scientific batches with conservative CPU limits."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import multiprocessing
import os
from pathlib import Path
import secrets
import time
from .science import canonical,digest
from .cosmos_compute import system,minimize_quadratic,uncertainty
from .genesis_simulation import simulate

GIB=1024**3
LEASE=300
MAX_TASKS=32
MAX_JOBS=50
FUNCTIONS={"linear-system":system,"quadratic-box":minimize_quadratic,"uncertainty":uncertainty,"ode":simulate}
REQUIRED={"linear-system":{"matrix","vector"},"quadratic-box":{"diagonal","linear","lower","upper"},
          "uncertainty":{"model","a_low","a_high","b_low","b_high"},"ode":{"model","rate","initial","duration"}}
OPTIONAL={"linear-system":set(),"quadratic-box":set(),"uncertainty":{"samples","seed"},"ode":{"steps","method","perturbation"}}

def read_small(path):
    try:
        return Path(path).read_text(encoding="ascii").strip()
    except (OSError,UnicodeError):
        return None

def hardware():
    cpu=os.cpu_count() or 1
    try:cpu=min(cpu,len(os.sched_getaffinity(0)))
    except (AttributeError,OSError):pass
    quota=read_small("/sys/fs/cgroup/cpu.max")
    if quota:
        try:
            q,p=quota.split()
            if q!="max":cpu=min(cpu,max(1,int(q)//int(p)))
        except (ValueError,ZeroDivisionError):pass
    available=None
    try:
        available=os.sysconf("SC_AVPHYS_PAGES")*os.sysconf("SC_PAGE_SIZE")
        if available<=0:available=None
    except (AttributeError,OSError,ValueError):pass
    cap=read_small("/sys/fs/cgroup/memory.max")
    used=read_small("/sys/fs/cgroup/memory.current")
    if cap and used and cap.isdecimal() and used.isdecimal():
        remaining=max(0,int(cap)-int(used))
        available=remaining if available is None else min(remaining,available)
    return {"cpu_budget":max(1,cpu),"available_ram_bytes":available,
            "gpu_probe_performed":False,"gpu_used":False,"scope":"local_best_effort_host_and_cgroup_v2"}

def choose_workers(info,requested=2):
    if type(requested) is not int or not 1<=requested<=4:
        raise ValueError("Worker cap must be 1–4")
    mem=info["available_ram_bytes"]
    if mem is not None and mem<256*1024**2:
        return 0
    return max(1,min(requested,info["cpu_budget"],1 if mem is None else max(1,mem//GIB),4))

def validate_tasks(tasks):
    if not isinstance(tasks,list) or not 1<=len(tasks)<=MAX_TASKS:
        raise ValueError("Batch requires 1–32 tasks")
    for t in tasks:
        if not isinstance(t,dict) or set(t)!={"tool","inputs"} or not isinstance(t["tool"],str) or t["tool"] not in FUNCTIONS or not isinstance(t["inputs"],dict):
            raise ValueError("Unsupported task")
        keys=set(t["inputs"])
        if not REQUIRED[t["tool"]]<=keys<=REQUIRED[t["tool"]]|OPTIONAL[t["tool"]]:
            raise ValueError("Invalid task arguments")
        if len(canonical(t).encode("utf-8"))>12000:
            raise ValueError("Task exceeds byte limit")
    return tasks

def execute(task):
    try:
        result=FUNCTIONS[task["tool"]](**task["inputs"])
        return {"status":"success","result":result}
    except (ValueError,TypeError,OverflowError,KeyError,IndexError) as exc:
        return {"status":"failed","error_type":type(exc).__name__}

class Queue:
    def __init__(self,store,clock=time.time,probe=hardware):
        self.store,self.clock,self.probe=store,clock,probe

    def initialize(self):
        with self.store.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS titan_jobs (id TEXT PRIMARY KEY, payload TEXT NOT NULL, checksum TEXT NOT NULL, created INTEGER NOT NULL, lease TEXT, expires INTEGER NOT NULL DEFAULT 0)")
            db.execute("CREATE TABLE IF NOT EXISTS titan_results (job_id TEXT NOT NULL REFERENCES titan_jobs(id) ON DELETE CASCADE, ordinal INTEGER NOT NULL, payload TEXT NOT NULL, checksum TEXT NOT NULL, PRIMARY KEY(job_id,ordinal))")

    def submit(self,tasks):
        tasks=validate_tasks(tasks)
        ident=secrets.token_urlsafe(18)
        data={"id":ident,"tasks":tasks,"version":"titan-batch-v1"}
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT count(*) FROM titan_jobs").fetchone()[0]>=MAX_JOBS:
                raise ValueError("Queue capacity reached")
            db.execute("INSERT INTO titan_jobs(id,payload,checksum,created) VALUES(?,?,?,?)",(ident,canonical(data),digest(data),int(self.clock())))
        return ident

    def _read(self,db,ident):
        row=db.execute("SELECT * FROM titan_jobs WHERE id=?",(ident,)).fetchone()
        if row is None:raise LookupError("Job unavailable")
        data=json.loads(row["payload"])
        if digest(data)!=row["checksum"] or data["id"]!=ident:
            raise RuntimeError("Job integrity mismatch")
        validate_tasks(data["tasks"])
        results={}
        for r in db.execute("SELECT * FROM titan_results WHERE job_id=? ORDER BY ordinal",(ident,)):
            value=json.loads(r["payload"])
            if digest(value)!=r["checksum"] or value["ordinal"]!=r["ordinal"] or value["job_id"]!=ident or not 0<=r["ordinal"]<len(data["tasks"]):
                raise RuntimeError("Result integrity mismatch")
            if value["task_sha256"]!=digest(data["tasks"][r["ordinal"]]):
                raise RuntimeError("Task binding mismatch")
            results[r["ordinal"]]=value
        return row,data,results

    def status(self,ident):
        with self.store.connect() as db:
            db.execute("BEGIN")
            row,data,results=self._read(db,ident)
        total=len(data["tasks"])
        failures=sum(r["status"]=="failed" for r in results.values())
        return {"id":ident,"total":total,"completed":len(results),"failed":failures,
                "status":("completed_with_errors" if failures else "completed") if len(results)==total else "pending",
                "results":[results[k] for k in sorted(results)],"scientific_claim_verified":False}

    def run(self,ident,requested=2,*,allow_compute=False):
        if allow_compute is not True:raise ValueError("Explicit compute authorization required")
        workers=choose_workers(self.probe(),requested)
        if workers==0:return {"status":"low_memory","id":ident}
        now=int(self.clock());lease=secrets.token_urlsafe(18)
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("UPDATE titan_jobs SET lease=NULL,expires=0 WHERE lease IS NOT NULL AND expires<=?",(now,))
            row,data,done=self._read(db,ident)
            if len(done)==len(data["tasks"]):return {"status":"already_completed","id":ident}
            if db.execute("SELECT 1 FROM titan_jobs WHERE lease IS NOT NULL").fetchone():
                return {"status":"busy","id":ident}
            pending=[(i,t) for i,t in enumerate(data["tasks"]) if i not in done][:workers]
            db.execute("UPDATE titan_jobs SET lease=?,expires=? WHERE id=?",(lease,now+LEASE,ident))
        try:
            if len(pending)==1:
                values=[execute(pending[0][1])]
            else:
                # Spawn avoids inheriting parent database state. No arbitrary executable tasks.
                with ProcessPoolExecutor(max_workers=len(pending),mp_context=multiprocessing.get_context("spawn")) as pool:
                    values=list(pool.map(execute,[t for i,t in pending]))
            with self.store.connect() as db:
                db.execute("BEGIN IMMEDIATE")
                row=db.execute("SELECT lease,expires FROM titan_jobs WHERE id=?",(ident,)).fetchone()
                if row is None or row["lease"]!=lease or row["expires"]<=int(self.clock()):
                    return {"status":"lease_lost","id":ident}
                for (i,t),v in zip(pending,values):
                    data={"job_id":ident,"ordinal":i,"task_sha256":digest(t),**v}
                    db.execute("INSERT INTO titan_results VALUES(?,?,?,?)",(ident,i,canonical(data),digest(data)))
        finally:
            with self.store.connect() as db:
                db.execute("UPDATE titan_jobs SET lease=NULL,expires=0 WHERE id=? AND lease=?",(ident,lease))
        return {"id":ident,"status":"batch_saved","saved":len(pending),"workers":len(pending)}

    def delete(self,ident):
        with self.store.connect() as db:
            return db.execute("DELETE FROM titan_jobs WHERE id=? AND (lease IS NULL OR expires<=?)",(ident,int(self.clock()))).rowcount==1

def main():
    from .config import Settings
    from .storage import Store
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    sub.add_parser("hardware")
    sub.add_parser("submit").add_argument("file",type=Path)
    for name in ("status","delete"):sub.add_parser(name).add_argument("id")
    run=sub.add_parser("run")
    run.add_argument("id");run.add_argument("--workers",type=int,default=2);run.add_argument("--allow-compute",action="store_true")
    a=p.parse_args()
    if a.action=="hardware":
        info=hardware();result={**info,"recommended_workers":choose_workers(info)}
    else:
        store=Store(Settings.from_env().database);store.initialize()
        q=Queue(store);q.initialize()
        if a.action=="submit":
            with a.file.open("rb") as f:raw=f.read(400000+1)
            if len(raw)>400000:p.error("Input exceeds limit")
            result={"id":q.submit(json.loads(raw))}
        elif a.action=="status":result=q.status(a.id)
        elif a.action=="delete":result={"deleted":q.delete(a.id)}
        else:result=q.run(a.id,a.workers,allow_compute=a.allow_compute)
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=="__main__":main()
