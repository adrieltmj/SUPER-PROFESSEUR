"""Private persistent bookmarks tied to exact document versions."""
import json
import secrets
import time
from .science import canonical,digest
from .prometheus_publications import evidence

class Memory:
    def __init__(self,store,documents,clock=time.time):
        self.store,self.documents,self.clock=store,documents,clock
    def initialize(self):
        with self.store.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS research_memory (owner INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, ident TEXT NOT NULL, payload TEXT NOT NULL, checksum TEXT NOT NULL, PRIMARY KEY(owner,ident))")
    def remember(self,owner,doi,start,end,label):
        if type(start) is not int or type(end) is not int or not isinstance(label,str) or not 1<=len(label.strip())<=120:
            raise ValueError("Invalid bookmark")
        records=self.documents._verified_records(owner)
        if doi not in records:raise LookupError("Document unavailable")
        r,h=records[doi]
        if not 0<=start<end<=len(r["text"]) or end-start>800 or not r["text"][start:end].strip():
            raise ValueError("Invalid passage")
        ident=secrets.token_urlsafe(18)
        data={"id":ident,"doi":doi,"document_sha256":h,"start":start,"end":end,"label":label.strip(),"created_at":int(self.clock())}
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT count(*) FROM research_memory WHERE owner=?",(owner,)).fetchone()[0]>=200:
                raise ValueError("Memory capacity reached")
            db.execute("INSERT INTO research_memory VALUES(?,?,?,?)",(owner,ident,canonical(data),digest(data)))
        return data
    def list(self,owner):
        records=self.documents._verified_records(owner)
        with self.store.connect() as db:
            rows=db.execute("SELECT ident,payload,checksum FROM research_memory WHERE owner=? ORDER BY ident",(owner,)).fetchall()
        out=[]
        for row in rows:
            r=json.loads(row["payload"])
            if digest(r)!=row["checksum"] or r["id"]!=row["ident"]:raise RuntimeError("Memory integrity mismatch")
            current=records.get(r["doi"])
            valid=current is not None and current[1]==r["document_sha256"]
            out.append(r|{"status":"current" if valid else "stale",
                         "evidence":evidence(*current,r["start"],r["end"]) if valid else None,
                         "scientific_claim_verified":False})
        return out
    def delete(self,owner,ident):
        with self.store.connect() as db:
            return db.execute("DELETE FROM research_memory WHERE owner=? AND ident=?",(owner,ident)).rowcount==1
