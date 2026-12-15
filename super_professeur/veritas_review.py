"""Private evidence review, never an automatic scientific truth or teaching gate."""
import json
import secrets
import time
from .science import canonical,digest

DECISIONS=("insufficient_evidence","supported_candidate","contested_candidate","rejected_candidate")
ROLES=("supports","challenges","context")
MAX_CASES=100
MAX_EVENTS=20

class Review:
    def __init__(self,store,clock=time.time):
        self.store,self.clock=store,clock

    def initialize(self):
        with self.store.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS veritas_cases (owner INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, ident TEXT NOT NULL, payload TEXT NOT NULL, sha256 TEXT NOT NULL, created_at INTEGER NOT NULL, PRIMARY KEY(owner,ident))")
            db.execute("CREATE TABLE IF NOT EXISTS veritas_events (owner INTEGER NOT NULL, ident TEXT NOT NULL, seq INTEGER NOT NULL, payload TEXT NOT NULL, sha256 TEXT NOT NULL, PRIMARY KEY(owner,ident,seq), FOREIGN KEY(owner,ident) REFERENCES veritas_cases(owner,ident) ON DELETE CASCADE)")

    def _source(self,db,owner,ref):
        row=db.execute("SELECT payload,checksum FROM research_docs_v3 WHERE owner=? AND doi=?",(owner,ref["doi"])).fetchone()
        if row is None:
            return None
        data=json.loads(row["payload"])
        if digest(data)!=row["checksum"] or data["doi"]!=ref["doi"]:
            raise RuntimeError("Document integrity mismatch")
        if row["checksum"]!=ref["document_sha256"]:
            return None
        start,end=ref["start"],ref["end"]
        if not 0<=start<end<=len(data["text"]) or end-start>800:
            return None
        excerpt=data["text"][start:end]
        if not excerpt.strip():
            return None
        return {"doi":ref["doi"],"source":data["source"],"title":data["title"],"license":data["license"],"attribution":data["attribution"],"rights_status":data["rights_status"],"excerpt":excerpt}

    def _case(self,db,owner,ident):
        row=db.execute("SELECT payload,sha256 FROM veritas_cases WHERE owner=? AND ident=?",(owner,ident)).fetchone()
        if row is None:
            raise LookupError("Review unavailable")
        data=json.loads(row["payload"])
        if digest(data)!=row["sha256"] or data["id"]!=ident:
            raise RuntimeError("Review integrity mismatch")
        return data,row["sha256"]

    def _events(self,db,owner,ident,root):
        rows=db.execute("SELECT seq,payload,sha256 FROM veritas_events WHERE owner=? AND ident=? ORDER BY seq",(owner,ident)).fetchall()
        previous=root
        events=[]
        for index,row in enumerate(rows,1):
            event=json.loads(row["payload"])
            if row["seq"]!=index or event["seq"]!=index or event["previous_sha256"]!=previous or digest(event)!=row["sha256"]:
                raise RuntimeError("Review chain integrity mismatch")
            previous=row["sha256"]
            events.append({**event,"sha256":previous})
        return events

    def create(self,owner,claim,refs):
        if not isinstance(claim,str) or not claim.strip() or len(claim)>1000 or not 1<=len(refs)<=6:
            raise ValueError("Invalid review bounds")
        normalized=[]
        seen=set()
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            for ref in refs:
                if ref["role"] not in ROLES or type(ref["start"]) is not int or type(ref["end"]) is not int:
                    raise ValueError("Invalid evidence reference")
                key=(ref["doi"],ref["start"],ref["end"])
                if key in seen:
                    raise ValueError("Duplicate evidence")
                seen.add(key)
                clean={k:ref[k] for k in ("doi","document_sha256","start","end","role")}
                if self._source(db,owner,clean) is None:
                    raise LookupError("Evidence unavailable or outdated")
                normalized.append(clean)
            if db.execute("SELECT count(*) FROM veritas_cases WHERE owner=?",(owner,)).fetchone()[0]>=MAX_CASES:
                raise ValueError("Review capacity reached")
            ident=secrets.token_urlsafe(24)
            data={"id":ident,"claim":claim.strip(),"references":normalized,"created_at":int(self.clock())}
            checksum=digest(data)
            db.execute("INSERT INTO veritas_cases VALUES(?,?,?,?,?)",(owner,ident,canonical(data),checksum,data["created_at"]))
        return {"id":ident,"sha256":checksum,"status":"unreviewed","scientific_claim_verified":False,"eligible_for_teaching_as_fact":False}

    def get(self,owner,ident):
        with self.store.connect() as db:
            db.execute("BEGIN")
            data,checksum=self._case(db,owner,ident)
            events=self._events(db,owner,ident,checksum)
            evidence=[{**ref,"document":self._source(db,owner,ref)} for ref in data["references"]]
        stale=any(item["document"] is None for item in evidence)
        return {"id":ident,"claim":data["claim"],"created_at":data["created_at"],"sha256":checksum,
                "evidence":evidence,"events":events,"status":"stale_evidence" if stale else (events[-1]["decision"] if events else "unreviewed"),
                "source_indicators":{"distinct_dois":len({r["doi"] for r in data["references"]}),"all_local_versions_current":not stale,"independence_verified":False,"peer_review_verified":False,"license_verified":False},
                "scientific_claim_verified":False,"eligible_for_teaching_as_fact":False}

    def decide(self,owner,ident,decision,rationale):
        if decision not in DECISIONS or not isinstance(rationale,str) or not rationale.strip() or len(rationale)>1500:
            raise ValueError("Invalid review decision")
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            data,checksum=self._case(db,owner,ident)
            events=self._events(db,owner,ident,checksum)
            if len(events)>=MAX_EVENTS:
                raise ValueError("Review history capacity reached")
            if any(self._source(db,owner,r) is None for r in data["references"]):
                raise ValueError("Evidence outdated; create a new review")
            if decision=="supported_candidate" and len({r["doi"] for r in data["references"] if r["role"]=="supports"})<2:
                raise ValueError("Two distinct supporting DOI records required; independence is not established")
            if decision=="contested_candidate" and not any(r["role"]=="challenges" for r in data["references"]):
                raise ValueError("Challenging evidence required")
            event={"seq":len(events)+1,"decision":decision,"rationale":rationale.strip(),"created_at":int(self.clock()),"reviewer_type":"account_owner_self_review","previous_sha256":events[-1]["sha256"] if events else checksum}
            sha=digest(event)
            db.execute("INSERT INTO veritas_events VALUES(?,?,?,?,?)",(owner,ident,event["seq"],canonical(event),sha))
        return {**event,"sha256":sha,"scientific_claim_verified":False,"eligible_for_teaching_as_fact":False}

    def list(self,owner):
        with self.store.connect() as db:
            rows=db.execute("SELECT ident FROM veritas_cases WHERE owner=? ORDER BY created_at DESC,ident",(owner,)).fetchall()
        result=[]
        for row in rows:
            try:
                case=self.get(owner,row["ident"])
            except LookupError:
                continue
            result.append({k:case[k] for k in ("id","claim","status","scientific_claim_verified","eligible_for_teaching_as_fact")})
        return result

    def delete(self,owner,ident):
        with self.store.connect() as db:
            return db.execute("DELETE FROM veritas_cases WHERE owner=? AND ident=?",(owner,ident)).rowcount==1
