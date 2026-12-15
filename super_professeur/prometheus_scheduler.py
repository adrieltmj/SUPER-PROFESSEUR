"""Operator-controlled recurring metadata acquisition. No daemon by default."""
import argparse
import json
import secrets
import time
from . import prometheus as doi
from . import prometheus_native as native
from .science import canonical, digest

PROVIDERS=doi.PROVIDERS+native.PROVIDERS
DAY=86400

def acquire(provider,query,rows):
    return (doi.acquire if provider in doi.PROVIDERS else native.acquire)(provider,query,rows)

class Scheduler:
    def __init__(self,store,clock=time.time,acquirer=acquire):
        self.store,self.clock,self.acquirer=store,clock,acquirer
        self.doi=doi.LiteratureIndex(store,clock)
        self.native=native.NativeIndex(store,clock)

    def initialize(self):
        self.doi.initialize()
        self.native.initialize()
        with self.store.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS research_plans (id TEXT PRIMARY KEY, provider TEXT NOT NULL, query TEXT NOT NULL, rows INTEGER NOT NULL, days INTEGER NOT NULL, next_at INTEGER NOT NULL, enabled INTEGER NOT NULL DEFAULT 0, failures INTEGER NOT NULL DEFAULT 0, lease TEXT, expires INTEGER NOT NULL DEFAULT 0)")
            db.execute("CREATE TABLE IF NOT EXISTS research_runs (id TEXT PRIMARY KEY, plan_id TEXT NOT NULL REFERENCES research_plans(id) ON DELETE CASCADE, started INTEGER NOT NULL, payload TEXT, checksum TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS research_versions (plan_id TEXT NOT NULL REFERENCES research_plans(id) ON DELETE CASCADE, ident TEXT NOT NULL, payload TEXT NOT NULL, checksum TEXT NOT NULL, PRIMARY KEY(plan_id,ident))")
            db.execute("CREATE TABLE IF NOT EXISTS research_budget (day INTEGER PRIMARY KEY, attempts INTEGER NOT NULL)")

    def add(self,provider,query,rows=10,days=1):
        if provider not in PROVIDERS or not isinstance(query,str) or not query.strip() or len(query)>300 or type(rows) is not int or not 1<=rows<=20 or type(days) is not int or not 1<=days<=30:
            raise ValueError("Invalid plan")
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT count(*) FROM research_plans").fetchone()[0]>=20:
                raise ValueError("Plan capacity reached")
            ident=secrets.token_urlsafe(18)
            db.execute("INSERT INTO research_plans(id,provider,query,rows,days,next_at) VALUES(?,?,?,?,?,?)",(ident,provider,query.strip(),rows,days,int(self.clock())))
        return ident

    def enable(self,ident,enabled=True):
        with self.store.connect() as db:
            return db.execute("UPDATE research_plans SET enabled=? WHERE id=?",(int(enabled),ident)).rowcount==1

    def list(self):
        with self.store.connect() as db:
            return [dict(r) for r in db.execute("SELECT id,provider,query,rows,days,next_at,enabled,failures FROM research_plans ORDER BY next_at,id")]

    def history(self,ident):
        with self.store.connect() as db:
            rows=db.execute("SELECT * FROM research_runs WHERE plan_id=? ORDER BY started DESC,id DESC LIMIT 30",(ident,)).fetchall()
        result=[]
        for row in rows:
            if row["payload"] is None:
                result.append({"id":row["id"],"status":"running"})
                continue
            data=json.loads(row["payload"])
            if digest(data)!=row["checksum"] or data["id"]!=row["id"]:
                raise RuntimeError("Run integrity mismatch")
            result.append({**data,"sha256":row["checksum"]})
        return result

    def _finish(self,db,plan,run,status,details,now):
        data={"id":run,"plan_id":plan["id"],"status":status,"finished":now,**details,"scientific_claim_verified":False,"eligible_for_training":False}
        db.execute("UPDATE research_runs SET payload=?,checksum=? WHERE id=?",(canonical(data),digest(data),run))
        failures=0 if status=="success" else min(plan["failures"]+1,5)
        delay=min(30,plan["days"]*2**failures)*DAY
        db.execute("UPDATE research_plans SET lease=NULL,expires=0,failures=?,next_at=? WHERE id=?",(failures,now+delay,plan["id"]))
        db.execute("DELETE FROM research_runs WHERE plan_id=? AND id NOT IN (SELECT id FROM research_runs WHERE plan_id=? ORDER BY started DESC,id DESC LIMIT 30)",(plan["id"],plan["id"]))
        return data

    def run_due(self,*,allow_network=False):
        if allow_network is not True:
            raise ValueError("Explicit network authorization required")
        now=int(self.clock())
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            for p in db.execute("SELECT * FROM research_plans WHERE lease IS NOT NULL AND expires<=?",(now,)).fetchall():
                self._finish(db,p,p["lease"],"interrupted",{},now)
            if db.execute("SELECT 1 FROM research_plans WHERE lease IS NOT NULL").fetchone():
                return {"status":"busy"}
            day=now//DAY
            budget=db.execute("SELECT attempts FROM research_budget WHERE day=?",(day,)).fetchone()
            if budget and budget[0]>=8:
                return {"status":"daily_budget_reached"}
            plan=db.execute("SELECT * FROM research_plans WHERE enabled=1 AND next_at<=? ORDER BY next_at,id LIMIT 1",(now,)).fetchone()
            if plan is None:
                return {"status":"nothing_due"}
            run=secrets.token_urlsafe(18)
            db.execute("INSERT INTO research_budget VALUES(?,1) ON CONFLICT(day) DO UPDATE SET attempts=attempts+1",(day,))
            db.execute("DELETE FROM research_budget WHERE day<?",(day-7,))
            db.execute("UPDATE research_plans SET lease=?,expires=? WHERE id=?",(run,now+300,plan["id"]))
            db.execute("INSERT INTO research_runs(id,plan_id,started) VALUES(?,?,?)",(run,plan["id"],now))
        try:
            raw=self.acquirer(plan["provider"],plan["query"],plan["rows"])
            if not isinstance(raw,list) or len(raw)>plan["rows"]:
                raise ValueError("Invalid acquisition result")
            if plan["provider"] in doi.PROVIDERS:
                records={p.doi:{**p.record(),"provider":plan["provider"]} for p in raw}
            else:
                records={p["identifier"]:native.record(p["provider"],p["identifier"],p["title"],p.get("year")) for p in raw}
                if any(r["provider"]!=plan["provider"] for r in records.values()):
                    raise ValueError("Provider mismatch")
            with self.store.connect() as db:
                db.execute("BEGIN IMMEDIATE")
                current=db.execute("SELECT * FROM research_plans WHERE id=?",(plan["id"],)).fetchone()
                finished=int(self.clock())
                if current is None or current["lease"]!=run:
                    return {"status":"lease_lost"}
                if current["expires"]<=finished or not current["enabled"]:
                    return self._finish(db,plan,run,"interrupted",{},finished)
                changes=[]
                for ident,r in sorted(records.items()):
                    checksum=digest(r)
                    old=db.execute("SELECT payload,checksum FROM research_versions WHERE plan_id=? AND ident=?",(plan["id"],ident)).fetchone()
                    previous=json.loads(old["payload"]) if old else None
                    if old and digest(previous)!=old["checksum"]:
                        raise RuntimeError("Version integrity mismatch")
                    if not old or old["checksum"]!=checksum:
                        changes.append({"identifier":ident,"kind":"updated" if old else "new_to_plan","previous":previous,"current":r,"previous_sha256":old["checksum"] if old else None,"sha256":checksum})
                    db.execute("INSERT INTO research_versions VALUES(?,?,?,?) ON CONFLICT(plan_id,ident) DO UPDATE SET payload=excluded.payload,checksum=excluded.checksum",(plan["id"],ident,canonical(r),checksum))
                if db.execute("SELECT count(*) FROM research_versions WHERE plan_id=?",(plan["id"],)).fetchone()[0]>2000:
                    raise ValueError("Version capacity reached")
                count=self.doi.ingest(plan["provider"],raw,transaction=db) if plan["provider"] in doi.PROVIDERS else self.native.ingest(raw,transaction=db)
                return self._finish(db,plan,run,"success",{"stored":count,"changes":changes,"unchanged":len(records)-len(changes)},finished)
        except Exception as exc:
            with self.store.connect() as db:
                db.execute("BEGIN IMMEDIATE")
                current=db.execute("SELECT lease FROM research_plans WHERE id=?",(plan["id"],)).fetchone()
                if current is None or current["lease"]!=run:
                    return {"status":"lease_lost"}
                return self._finish(db,plan,run,"failed",{"error_type":type(exc).__name__},int(self.clock()))

def main():
    from .config import Settings
    from .storage import Store
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    add=sub.add_parser("add")
    add.add_argument("provider",choices=PROVIDERS)
    add.add_argument("query")
    add.add_argument("--rows",type=int,default=10)
    add.add_argument("--days",type=int,default=1)
    for name in ("enable","disable","history"):
        sub.add_parser(name).add_argument("id")
    sub.add_parser("list")
    sub.add_parser("run-due").add_argument("--allow-network",action="store_true")
    a=p.parse_args()
    store=Store(Settings.from_env().database)
    store.initialize()
    s=Scheduler(store)
    s.initialize()
    try:
        if a.action=="add":
            result={"id":s.add(a.provider,a.query,a.rows,a.days),"enabled":False}
        elif a.action in ("enable","disable"):
            result={"updated":s.enable(a.id,a.action=="enable")}
        elif a.action=="list":
            result=s.list()
        elif a.action=="history":
            result=s.history(a.id)
        else:
            result=s.run_due(allow_network=a.allow_network)
    except ValueError as exc:
        p.exit(2,str(exc)+"\n")
    print(json.dumps(result,ensure_ascii=False))
    if isinstance(result,dict) and result.get("status")=="failed":
        p.exit(1)

if __name__=="__main__":
    main()
