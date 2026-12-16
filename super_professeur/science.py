"""Bounded scientific metadata, reproducible calculations and review queue."""
from dataclasses import asdict, dataclass
from fractions import Fraction
import hashlib
import json
import re
import secrets
import time
from urllib.parse import quote
from .math_tools import rational
from .knowledge import terms

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False)

def digest(value):
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()

@dataclass(frozen=True)
class Publication:
    doi: str
    title: str
    year: int | None = None
    kind: str = "unknown"

    def __post_init__(self):
        if not all(isinstance(v,str) for v in (self.doi,self.title,self.kind)):
            raise ValueError("Invalid publication field types")
        if not re.fullmatch(r"10\.[0-9]{4,9}/[^\s\x00-\x1f\x7f]{1,300}",self.doi) or self.doi!=self.doi.lower():
            raise ValueError("Invalid normalized DOI")
        if not self.title.strip() or len(self.title)>500 or len(self.kind)>80:
            raise ValueError("Invalid publication metadata")
        if self.year is not None and (type(self.year) is not int or not 1000<=self.year<=2200):
            raise ValueError("Invalid year")

    def record(self):
        return {**asdict(self),"source":"https://doi.org/"+quote(self.doi,safe="/"),"provider":"crossref","status":"metadata_only","scientific_claim_verified":False}

# Explicit algorithms, no arbitrary code, filesystem or network.
PROTOCOLS={"constant-acceleration-v1":("velocity","acceleration","seconds"),
           "kinetic-energy-v1":("mass","velocity"),
           "ohm-law-v1":("current","resistance"),
           "pendulum-small-angle-squared-v1":("length","gravity")}

def calculate(protocol, inputs):
    if protocol not in PROTOCOLS or set(inputs)!=set(PROTOCOLS[protocol]):
        raise ValueError("Unknown protocol or invalid inputs")
    values={key:rational(value) for key,value in inputs.items()}
    if any(abs(v)>10**9 for v in values.values()):
        raise ValueError("Input magnitude exceeds laboratory bounds")
    if protocol=="constant-acceleration-v1":
        v,a,t=(values[k] for k in PROTOCOLS[protocol])
        if t<0: raise ValueError("Time must be nonnegative")
        results={"displacement_m":v*t+a*t*t/2,"final_velocity_m_s":v+a*t}
        assumptions="One-dimensional constant acceleration in classical mechanics."
    elif protocol=="kinetic-energy-v1":
        m,v=(values[k] for k in PROTOCOLS[protocol])
        if m<=0: raise ValueError("Mass must be positive")
        results={"energy_J":m*v*v/2}
        assumptions="Classical point mass; nonrelativistic velocity."
    elif protocol=="ohm-law-v1":
        i,r=(values[k] for k in PROTOCOLS[protocol])
        if r<0: raise ValueError("Resistance must be nonnegative")
        results={"voltage_V":i*r,"power_W":i*i*r}
        assumptions="Ideal linear resistor, steady state; mathematical model only."
    else:
        l,g=(values[k] for k in PROTOCOLS[protocol])
        if l<=0 or g<=0: raise ValueError("Length and gravity must be positive")
        results={"period_squared_over_4pi_squared_s2":l/g}
        assumptions="Ideal simple pendulum, small-angle approximation; normalized period squared."
    return {"protocol":protocol,"inputs":{k:str(v) for k,v in values.items()},
            "results":{k:str(v) for k,v in results.items()},"assumptions":assumptions,
            "status":"model_calculation","physical_validation":False,"original_discovery":False}

class Science:
    def __init__(self,store,clock=time.time):
        self.store,self.clock=store,clock

    def initialize(self):
        with self.store.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS publications (doi TEXT PRIMARY KEY,payload TEXT NOT NULL,sha256 TEXT NOT NULL,updated_at INTEGER NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS experiments (id TEXT PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,payload TEXT NOT NULL,sha256 TEXT NOT NULL,created_at INTEGER NOT NULL)")
            db.execute("CREATE INDEX IF NOT EXISTS experiments_owner ON experiments(user_id,created_at)")
            db.execute("CREATE TABLE IF NOT EXISTS proposals (id TEXT PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,question TEXT NOT NULL,method TEXT NOT NULL,experiment_id TEXT REFERENCES experiments(id),created_at INTEGER NOT NULL)")
            db.execute("CREATE INDEX IF NOT EXISTS proposals_owner ON proposals(user_id,created_at)")

    def ingest(self,publications):
        if len(publications)>20:
            raise ValueError("Batch too large")
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            for pub in publications:
                data=pub.record()
                exists=db.execute("SELECT 1 FROM publications WHERE doi=?",(pub.doi,)).fetchone()
                if not exists and db.execute("SELECT count(*) FROM publications").fetchone()[0]>=10000:
                    raise ValueError("Publication capacity reached")
                db.execute("INSERT INTO publications VALUES(?,?,?,?) ON CONFLICT(doi) DO UPDATE SET payload=excluded.payload,sha256=excluded.sha256,updated_at=excluded.updated_at",(pub.doi,canonical(data),digest(data),int(self.clock())))
        return len({p.doi for p in publications})

    def search(self,query,limit=10):
        if not 1<=len(query)<=300 or not 1<=limit<=20:
            raise ValueError("Invalid search bounds")
        q=terms(query)
        with self.store.connect() as db:
            rows=db.execute("SELECT payload,sha256 FROM publications").fetchall()
        matches=[]
        for row in rows:
            record=json.loads(row["payload"])
            if digest(record)!=row["sha256"]:
                raise RuntimeError("Publication integrity mismatch")
            score=len(q & terms(record["title"]))
            if score:
                matches.append((score,record["doi"],{**record,"sha256":row["sha256"]}))
        return [r for _,_,r in sorted(matches,key=lambda x:(-x[0],x[1]))[:limit]]

    def run(self,user_id,protocol,inputs):
        result=calculate(protocol,inputs)
        ident=secrets.token_urlsafe(24)
        checksum=digest(result)
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT count(*) FROM experiments WHERE user_id=?",(user_id,)).fetchone()[0]>=1000:
                raise ValueError("Experiment capacity reached")
            db.execute("INSERT INTO experiments VALUES(?,?,?,?,?)",(ident,user_id,canonical(result),checksum,int(self.clock())))
        return {"id":ident,**result,"sha256":checksum}

    def get(self,user_id,ident):
        with self.store.connect() as db:
            row=db.execute("SELECT payload,sha256 FROM experiments WHERE id=? AND user_id=?",(ident,user_id)).fetchone()
        if row is None: raise LookupError("Experiment unavailable")
        data=json.loads(row["payload"])
        if digest(data)!=row["sha256"]: raise RuntimeError("Experiment integrity mismatch")
        return {"id":ident,**data,"sha256":row["sha256"]}

    def reproduce(self,user_id,ident):
        original=self.get(user_id,ident)
        rerun=calculate(original["protocol"],original["inputs"])
        return {"id":ident,"matches":digest(rerun)==original["sha256"],"sha256":digest(rerun),
                "status":"same_implementation_reexecution","independent_verification":False,"physical_validation":False}

    def propose(self,user_id,question,method,experiment_id=None):
        if not question.strip() or len(question)>300 or not method.strip() or len(method)>2000:
            raise ValueError("Invalid proposal")
        if experiment_id is not None: self.get(user_id,experiment_id)
        ident=secrets.token_urlsafe(24)
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT count(*) FROM proposals WHERE user_id=?",(user_id,)).fetchone()[0]>=100:
                raise ValueError("Proposal capacity reached")
            db.execute("INSERT INTO proposals VALUES(?,?,?,?,?,?)",(ident,user_id,question,method,experiment_id,int(self.clock())))
        return {"id":ident,"status":"hypothesis","eligible_for_teaching_as_fact":False}

    def proposals(self,user_id):
        with self.store.connect() as db:
            rows=db.execute("SELECT id,question,method,experiment_id,created_at FROM proposals WHERE user_id=? ORDER BY created_at DESC,id",(user_id,)).fetchall()
        return [{**dict(r),"status":"hypothesis","eligible_for_teaching_as_fact":False} for r in rows]
