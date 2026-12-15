"""Private version monitoring. A changed source is not necessarily obsolete."""
import json
import time
from .science import canonical,digest

class Freshness:
    def __init__(self,store,clock=time.time):
        self.store,self.clock=store,clock
    def initialize(self):
        with self.store.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS research_watch_v4 (owner INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, doi TEXT NOT NULL, payload TEXT NOT NULL, checksum TEXT NOT NULL, PRIMARY KEY(owner,doi))")
    def _current(self,db,owner,doi):
        row=db.execute("SELECT payload,checksum FROM research_docs_v3 WHERE owner=? AND doi=?",(owner,doi)).fetchone()
        if row is None:return None
        record=json.loads(row["payload"])
        if record["doi"]!=doi or digest(record)!=row["checksum"]:raise RuntimeError("Document integrity mismatch")
        return record,row["checksum"]
    def _watch(self,row):
        data=json.loads(row["payload"])
        if digest(data)!=row["checksum"] or data["doi"]!=row["doi"]:raise RuntimeError("Watch integrity mismatch")
        return data
    def track(self,owner,doi,days=30):
        if type(days) is not int or not 1<=days<=365:raise ValueError("Review period must be 1–365 days")
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            current=self._current(db,owner,doi)
            if current is None:raise LookupError("Document unavailable")
            if db.execute("SELECT 1 FROM research_watch_v4 WHERE owner=? AND doi=?",(owner,doi)).fetchone():
                raise ValueError("Document already tracked")
            if db.execute("SELECT count(*) FROM research_watch_v4 WHERE owner=?",(owner,)).fetchone()[0]>=100:
                raise ValueError("Watch capacity reached")
            now=int(self.clock())
            data={"doi":doi,"document_sha256":current[1],"tracked_at":now,"review_due_at":now+days*86400,
                  "review_period_days":days,"revision":1,"previous_watch_sha256":None}
            db.execute("INSERT INTO research_watch_v4 VALUES(?,?,?,?)",(owner,doi,canonical(data),digest(data)))
        return data|{"watch_sha256":digest(data),"scientific_claim_verified":False}
    def status(self,owner):
        now=int(self.clock());result=[]
        with self.store.connect() as db:
            db.execute("BEGIN")
            for row in db.execute("SELECT doi,payload,checksum FROM research_watch_v4 WHERE owner=? ORDER BY doi",(owner,)).fetchall():
                data=self._watch(row);current=self._current(db,owner,data["doi"])
                status="source_missing" if current is None else "source_changed" if current[1]!=data["document_sha256"] else "review_due" if now>=data["review_due_at"] else "unchanged"
                result.append(data|{"watch_sha256":row["checksum"],"status":status,
                    "current_document_sha256":current[1] if current else None,"scientific_obsolescence_proved":False,
                    "review_required":status!="unchanged"})
        return {"items":result,"network_used":False,"automatic_knowledge_promotion":False}
    def refresh(self,owner,doi,expected_watch_sha256,expected_document_sha256):
        # Explicit acknowledgement, not approval of the scientific content.
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT doi,payload,checksum FROM research_watch_v4 WHERE owner=? AND doi=?",(owner,doi)).fetchone()
            if row is None:raise LookupError("Watch unavailable")
            old=self._watch(row);current=self._current(db,owner,doi)
            if current is None:raise LookupError("Document unavailable")
            if row["checksum"]!=expected_watch_sha256 or current[1]!=expected_document_sha256:
                raise ValueError("Watch or document changed; inspect again")
            now=int(self.clock())
            data=old|{"document_sha256":current[1],"tracked_at":now,"review_due_at":now+old["review_period_days"]*86400,
                      "revision":old["revision"]+1,"previous_watch_sha256":row["checksum"]}
            db.execute("UPDATE research_watch_v4 SET payload=?,checksum=? WHERE owner=? AND doi=?",(canonical(data),digest(data),owner,doi))
        return data|{"watch_sha256":digest(data),"acknowledgement_only":True,"scientific_claim_verified":False}
    def delete(self,owner,doi):
        with self.store.connect() as db:
            return db.execute("DELETE FROM research_watch_v4 WHERE owner=? AND doi=?",(owner,doi)).rowcount==1

def transmission(review,owner,ident):
    case=review.get(owner,ident)
    indicators=case["source_indicators"]
    reasons=[]
    if not indicators["all_local_versions_current"]:reasons.append("outdated_evidence")
    if case["status"]!="supported_candidate":reasons.append("not_supported_candidate")
    if len({r["doi"] for r in case["evidence"] if r["role"]=="supports"})<2:reasons.append("insufficient_distinct_support")
    if any(r["role"]=="challenges" for r in case["evidence"]):reasons.append("challenging_evidence")
    if not indicators["independence_verified"]:reasons.append("independence_unverified")
    if not indicators["peer_review_verified"]:reasons.append("peer_review_unverified")
    if not indicators["license_verified"]:reasons.append("rights_unverified")
    data={"review_id":ident,"case_sha256":case["sha256"],"review_status":case["status"],
          "latest_event_sha256":case["events"][-1]["sha256"] if case["events"] else None,
          "reasons":reasons,"status":"withhold_as_established_fact",
          "eligible_for_automatic_training":False,"eligible_for_teaching_as_fact":False,
          "scientific_claim_verified":False}
    return data|{"report_sha256":digest(data)}
