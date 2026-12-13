"""Operator-only correction journal; no autonomous publication or model training.

Proposer/reviewer identifiers are audit labels, not authenticated identities.
The application does not expose this experimental module over HTTP.
"""
from dataclasses import asdict, replace
import hashlib
import json
import re
from .knowledge import Document, MAX_DOCUMENTS

MAX_PROPOSALS=256
ACTOR=re.compile(r"[a-zA-Z0-9_-]{3,80}")
def actor(value):
    if not isinstance(value,str) or not ACTOR.fullmatch(value):
        raise ValueError("Explicit operator label required")
    return value.casefold()

def digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def bounded(value,limit):
    if not isinstance(value,str) or not value.strip() or len(value)>limit:
        raise ValueError("Invalid review text")
    return value.strip()

class CorrectionJournal:
    def __init__(self,store):
        self.store=store
    def initialize(self):
        with self.store.connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS knowledge_corrections (
                id TEXT PRIMARY KEY, payload TEXT NOT NULL, checksum TEXT NOT NULL
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS knowledge_correction_reviews (
                proposal_id TEXT PRIMARY KEY REFERENCES knowledge_corrections(id),
                payload TEXT NOT NULL, checksum TEXT NOT NULL
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS knowledge_correction_applications (
                proposal_id TEXT PRIMARY KEY REFERENCES knowledge_corrections(id),
                payload TEXT NOT NULL, checksum TEXT NOT NULL
            )""")

    @staticmethod
    def _current(db,ident):
        row=db.execute("SELECT payload,digest FROM knowledge WHERE id=? ORDER BY revision DESC LIMIT 1",(ident,)).fetchone()
        if row is None:
            raise LookupError("Reference unavailable")
        doc=Document(**json.loads(row["payload"]))
        if doc.digest!=row["digest"]:
            raise RuntimeError("Knowledge checksum mismatch")
        return doc

    @staticmethod
    def _read(row):
        if row is None:
            raise LookupError("Journal record unavailable")
        payload=json.loads(row["payload"])
        if digest(payload)!=row["checksum"]:
            raise RuntimeError("Journal checksum mismatch")
        return payload

    def propose(self,ident,expected_digest,body,source,reason,proposer):
        proposer=actor(proposer)
        reason=bounded(reason,2000)
        if not isinstance(body,str) or not isinstance(source,str):
            raise ValueError("Document text and source must be strings")
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            current=self._current(db,ident)
            if current.status!="curated_reference" or current.digest!=expected_digest:
                raise ValueError("Current curated revision required")
            candidate=replace(current,body=body,source=source,revision=current.revision+1,
                              status="unreviewed",reviewer="")
            if (candidate.body,candidate.source)==(current.body,current.source):
                raise ValueError("No knowledge change")
            payload={"base_sha256":current.digest,"candidate":asdict(candidate),"reason":reason,"proposer":proposer}
            key=digest(payload)
            row=db.execute("SELECT payload,checksum FROM knowledge_corrections WHERE id=?",(key,)).fetchone()
            if row:
                if digest(self._read(row))!=key:
                    raise RuntimeError("Proposal identity mismatch")
                return key
            if db.execute("SELECT count(*) FROM knowledge_corrections").fetchone()[0]>=MAX_PROPOSALS:
                raise ValueError("Correction journal full")
            db.execute("INSERT INTO knowledge_corrections VALUES(?,?,?)",(key,json.dumps(payload,ensure_ascii=False),key))
            return key

    def review(self,key,reviewer,decision,evidence):
        reviewer=actor(reviewer)
        evidence=bounded(evidence,4000)
        if decision not in {"approve","reject"}:
            raise ValueError("Invalid review decision")
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            proposal=self._read(db.execute("SELECT payload,checksum FROM knowledge_corrections WHERE id=?",(key,)).fetchone())
            if digest(proposal)!=key:
                raise RuntimeError("Proposal identity mismatch")
            if reviewer==proposal["proposer"]:
                raise ValueError("Separate reviewer label required")
            if db.execute("SELECT 1 FROM knowledge_correction_reviews WHERE proposal_id=?",(key,)).fetchone():
                raise ValueError("Review already recorded")
            payload={"proposal_id":key,"reviewer":reviewer,"decision":decision,"evidence":evidence}
            db.execute("INSERT INTO knowledge_correction_reviews VALUES(?,?,?)",(key,json.dumps(payload,ensure_ascii=False),digest(payload)))

    def apply(self,key,operator):
        operator=actor(operator)
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            proposal=self._read(db.execute("SELECT payload,checksum FROM knowledge_corrections WHERE id=?",(key,)).fetchone())
            review=self._read(db.execute("SELECT payload,checksum FROM knowledge_correction_reviews WHERE proposal_id=?",(key,)).fetchone())
            if digest(proposal)!=key or review["proposal_id"]!=key:
                raise RuntimeError("Journal identity mismatch")
            if review["decision"]!="approve":
                raise ValueError("Approved review required")
            if operator in {proposal["proposer"],review["reviewer"]}:
                raise ValueError("Separate application operator label required")
            if db.execute("SELECT 1 FROM knowledge_correction_applications WHERE proposal_id=?",(key,)).fetchone():
                raise ValueError("Correction already applied")
            candidate=Document(**proposal["candidate"])
            current=self._current(db,candidate.id)
            if current.status!="curated_reference" or current.digest!=proposal["base_sha256"] or candidate.revision!=current.revision+1:
                raise ValueError("Stale proposal; review a new revision")
            if db.execute("SELECT count(*) FROM knowledge").fetchone()[0]>=MAX_DOCUMENTS:
                raise ValueError("Corpus limit reached")
            published=replace(candidate,status="curated_reference",reviewer=review["reviewer"])
            db.execute("INSERT INTO knowledge VALUES(?,?,?,?)",(published.id,published.revision,json.dumps(asdict(published),ensure_ascii=False),published.digest))
            event={"proposal_id":key,"operator":operator,"previous_sha256":current.digest,
                   "published_sha256":published.digest,"revision":published.revision}
            db.execute("INSERT INTO knowledge_correction_applications VALUES(?,?,?)",(key,json.dumps(event,ensure_ascii=False),digest(event)))
            return published.public()

    def inspect(self,key):
        with self.store.connect() as db:
            db.execute("BEGIN")
            proposal=self._read(db.execute("SELECT payload,checksum FROM knowledge_corrections WHERE id=?",(key,)).fetchone())
            if digest(proposal)!=key:
                raise RuntimeError("Proposal identity mismatch")
            result={"proposal":proposal,"review":None,"application":None,"independently_validated":False}
            for table,field in (("knowledge_correction_reviews","review"),("knowledge_correction_applications","application")):
                row=db.execute("SELECT payload,checksum FROM "+table+" WHERE proposal_id=?",(key,)).fetchone()
                if row:
                    event=self._read(row)
                    if event["proposal_id"]!=key:raise RuntimeError("Journal identity mismatch")
                    result[field]=event
            result["status"]="applied" if result["application"] else result["review"]["decision"] if result["review"] else "quarantined"
            return result
