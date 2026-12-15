"""Owner-scoped opt-in memory of recomputable structured deductions."""
import json
import secrets
import time
from .science import canonical,digest
from .logos_deduction import deduce,VERSION

class VerifiedMemory:
    def __init__(self,store,clock=time.time):self.store,self.clock=store,clock
    def initialize(self):
        with self.store.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS sapiens_verified_memory (id TEXT PRIMARY KEY,owner INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,payload TEXT NOT NULL,checksum TEXT NOT NULL,created INTEGER NOT NULL)")
            db.execute("CREATE INDEX IF NOT EXISTS sapiens_verified_owner ON sapiens_verified_memory(owner,created)")
    def save(self,owner,model,facts,goal,*,confirmed=False):
        if confirmed is not True:raise ValueError("Explicit memory consent required")
        result=deduce(model,facts,goal)
        if result["status"]!="verified_within_model":raise ValueError("Only consistent determined deductions can be saved")
        ident=secrets.token_urlsafe(24);now=int(self.clock())
        data={"id":ident,"version":VERSION,"model":model,"facts":result["facts"],"goal":goal,"deduction_sha256":result["report_sha256"]}
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT count(*) FROM sapiens_verified_memory WHERE owner=?",(owner,)).fetchone()[0]>=100:raise ValueError("Memory capacity reached")
            db.execute("INSERT INTO sapiens_verified_memory VALUES(?,?,?,?,?)",(ident,owner,canonical(data),digest(data),now))
        return {"id":ident,"created":now,"deduction":result,"training_allowed":False}
    def _read(self,row):
        data=json.loads(row["payload"])
        if data["id"]!=row["id"] or digest(data)!=row["checksum"]:raise RuntimeError("Stored memory integrity failure")
        if data["version"]!=VERSION:return {"id":data["id"],"status":"stale_model_version","deduction":None}
        result=deduce(data["model"],data["facts"],data["goal"])
        if result["report_sha256"]!=data["deduction_sha256"]:return {"id":data["id"],"status":"stale_or_changed_result","deduction":None}
        return {"id":data["id"],"status":"recomputed","created":row["created"],"deduction":result,"training_allowed":False}
    def get(self,owner,ident):
        with self.store.connect() as db:
            row=db.execute("SELECT * FROM sapiens_verified_memory WHERE owner=? AND id=?",(owner,ident)).fetchone()
        if row is None:raise LookupError("Memory unavailable")
        return self._read(row)
    def list(self,owner):
        with self.store.connect() as db:
            rows=db.execute("SELECT * FROM sapiens_verified_memory WHERE owner=? ORDER BY created DESC,id",(owner,)).fetchall()
        return {"memories":[self._read(r) for r in rows],"training_allowed":False}
    def delete(self,owner,ident):
        with self.store.connect() as db:
            if db.execute("DELETE FROM sapiens_verified_memory WHERE owner=? AND id=?",(owner,ident)).rowcount!=1:raise LookupError("Memory unavailable")
        return {"deleted":True}
