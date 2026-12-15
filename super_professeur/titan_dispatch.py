"""Bounded remote operator exchange with durable replay rejection."""
import json
import time
from .science import canonical,digest
from .titan_exchange import check_job,run,verify,MAX_BYTES

class Dispatch:
    def __init__(self,store,clock=time.time):
        self.store,self.clock=store,clock
    def initialize(self):
        with self.store.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS titan_dispatch (job_id TEXT PRIMARY KEY, job_sha TEXT NOT NULL, expires INTEGER NOT NULL, state TEXT NOT NULL, result TEXT, result_sha TEXT)")
    def execute_once(self,bundle,key,*,allow_compute=False):
        if allow_compute is not True:raise ValueError("Explicit compute permission required")
        job=check_job(bundle,key,self.clock)
        sha=digest(bundle)
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM titan_dispatch WHERE expires<=?",(int(self.clock()),))
            row=db.execute("SELECT job_sha,state,result,result_sha FROM titan_dispatch WHERE job_id=?",(job["id"],)).fetchone()
            if row:
                if row["job_sha"]!=sha:raise ValueError("Job identifier collision")
                if row["state"]!="completed":raise ValueError("Job already reserved or failed")
                result=json.loads(row["result"])
                if digest(result)!=row["result_sha"]:raise RuntimeError("Stored result integrity mismatch")
                verify(bundle,result,key,clock=self.clock)
                return {"status":"cached_result","result":result}
            if db.execute("SELECT count(*) FROM titan_dispatch").fetchone()[0]>=100:
                raise ValueError("Dispatch capacity reached")
            db.execute("INSERT INTO titan_dispatch VALUES(?,?,?,?,?,?)",(job["id"],sha,job["expires"],"reserved",None,None))
        # Reservation is persisted before execution. A crash leaves it reserved until expiry.
        try:
            result=run(bundle,key,allow_compute=True,clock=self.clock)
            payload=canonical(result)
            if len(payload.encode())>MAX_BYTES:raise ValueError("Result too large")
            with self.store.connect() as db:
                db.execute("BEGIN IMMEDIATE")
                changed=db.execute("UPDATE titan_dispatch SET state='completed',result=?,result_sha=? WHERE job_id=? AND job_sha=? AND state='reserved'",
                                   (payload,digest(result),job["id"],sha)).rowcount
                if changed!=1:raise RuntimeError("Reservation lost")
            return {"status":"executed","result":result}
        except Exception:
            with self.store.connect() as db:
                db.execute("UPDATE titan_dispatch SET state='failed' WHERE job_id=? AND job_sha=? AND state='reserved'",(job["id"],sha))
            raise
