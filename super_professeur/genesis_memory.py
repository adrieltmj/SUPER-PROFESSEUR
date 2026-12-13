"""SUPREME VII: bounded, owner-isolated, append-only scientific research journal.

Hash chaining detects inconsistent history, not malicious rewriting by a database
administrator. Keep the head with an independent custodian to detect truncation.
No automatic publication, corpus ingestion or neural learning.
"""
import json
import re
import time
from .genesis_certificates import checksum,verify,unique_object,reject_constant

VERSION="genesis-research-memory-v1"
MAX_EVENTS=128
MAX_EVENT_BYTES=128*1024
TOPIC=re.compile(r"[A-Za-z0-9_-]{1,64}")
HEX=re.compile(r"[0-9a-f]{64}")

def text(value,limit):
    if not isinstance(value,str) or not value.strip() or len(value)>limit:
        raise ValueError("Invalid research text")
    return value.strip()

def identifier(value):
    if not isinstance(value,str) or not TOPIC.fullmatch(value):raise ValueError("Invalid research topic")
    return value

def encode(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)

def bounded_payload(payload):
    raw=encode(payload)
    if len(raw.encode("utf-8"))>MAX_EVENT_BYTES:raise ValueError("Research event exceeds storage limit")
    return raw

def evidence_metadata(report):
    if not isinstance(report,dict):raise ValueError("Expected a scientific report")
    bounded_payload(report)
    digest=report.get("sha256")
    if not isinstance(digest,str) or not HEX.fullmatch(digest) or checksum({k:v for k,v in report.items() if k!="sha256"})!=digest:
        raise ValueError("Evidence report checksum mismatch")
    protocol=text(report.get("protocol"),100)
    status=text(report.get("status"),100)
    if protocol in ("genesis-falsification-v1","genesis-optimization-v1"):
        checked=verify(report)
        return {"protocol":protocol,"reported_status":status,"source_sha256":digest,
                "verification_scope":"separate_mathematical_certificate","mathematical_result":checked["result"]}
    # All other report protocols remain quarantined assertions, including
    # neural scores and empirical claims. A matching hash is not verification.
    return {"protocol":protocol,"reported_status":status,"source_sha256":digest,
            "verification_scope":"checksum_only_unverified_report","mathematical_result":None}

class ResearchJournal:
    def __init__(self,store,clock=time.time):
        self.store,self.clock=store,clock

    def initialize(self):
        with self.store.connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS genesis_research_events (
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                sequence INTEGER NOT NULL, payload TEXT NOT NULL, sha256 TEXT NOT NULL,
                PRIMARY KEY(user_id,sequence), UNIQUE(user_id,sha256)
            )""")

    def _history(self,db,user_id):
        rows=db.execute("SELECT sequence,payload,sha256 FROM genesis_research_events WHERE user_id=? ORDER BY sequence LIMIT ?",(user_id,MAX_EVENTS+1)).fetchall()
        if len(rows)>MAX_EVENTS:raise RuntimeError("Research history exceeds bound")
        head=None;topics={};events=[]
        for i,row in enumerate(rows,1):
            try:
                event=json.loads(row["payload"],object_pairs_hook=unique_object,parse_constant=reject_constant)
                if (row["sequence"]!=i or event["sequence"]!=i or event["owner"]!=user_id
                    or event["protocol"]!=VERSION or checksum(event)!=row["sha256"]
                    or event["previous_sha256"]!=head
                    or event["topic_previous_sha256"]!=topics.get(event["topic"])):
                    raise ValueError("Invalid chain")
                kind=event["kind"];payload=event["payload"]
                if kind=="hypothesis":
                    if event["topic"] in topics:raise ValueError("Duplicate initial hypothesis")
                elif kind not in ("revision","evidence","review") or event["topic"] not in topics:
                    raise ValueError("Invalid topic progression")
                if (event["eligible_for_teaching_as_fact"] is not False or event["independent_validation"] is not False
                    or event["eligible_for_neural_training"] is not False):
                    raise ValueError("Invalid qualification flags")
                if kind=="evidence":
                    # Do not re-run costly certificates during every list.
                    # Validate content linkage and the recorded classification.
                    report=payload["report"];meta=payload["metadata"]
                    if checksum({k:v for k,v in report.items() if k!="sha256"})!=report["sha256"] or meta["source_sha256"]!=report["sha256"]:
                        raise ValueError("Broken evidence linkage")
                head=row["sha256"];topics[event["topic"]]=head
                events.append({**event,"sha256":head})
            except (ValueError,TypeError,KeyError,AttributeError,RecursionError) as exc:
                raise RuntimeError("Research history integrity mismatch") from exc
        return events,head,topics

    def _append(self,user_id,topic,kind,payload,expected_head):
        topic=identifier(topic)
        if expected_head is not None and (not isinstance(expected_head,str) or not HEX.fullmatch(expected_head)):
            raise ValueError("Expected current journal head or null")
        bounded_payload(payload)
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            events,head,topics=self._history(db,user_id)
            if head!=expected_head:raise ValueError("Stale research journal head")
            if len(events)>=MAX_EVENTS:raise ValueError("Research journal capacity reached")
            if kind=="hypothesis" and topic in topics:raise ValueError("Topic already exists")
            if kind!="hypothesis" and topic not in topics:raise LookupError("Research topic unavailable")
            if kind=="evidence":
                source=payload["metadata"]["source_sha256"]
                if any(e["topic"]==topic and e["kind"]=="evidence" and e["payload"]["metadata"]["source_sha256"]==source for e in events):
                    raise ValueError("Evidence already recorded for topic")
            event={"protocol":VERSION,"owner":user_id,"sequence":len(events)+1,"topic":topic,"kind":kind,
                   "created_at":int(self.clock()),"previous_sha256":head,"topic_previous_sha256":topics.get(topic),
                   "payload":payload,"eligible_for_teaching_as_fact":False,"independent_validation":False,
                   "eligible_for_neural_training":False}
            raw=bounded_payload(event);digest=checksum(event)
            db.execute("INSERT INTO genesis_research_events VALUES(?,?,?,?)",(user_id,event["sequence"],raw,digest))
        return {**event,"sha256":digest}

    def hypothesis(self,user_id,topic,statement,scope,*,expected_head):
        return self._append(user_id,topic,"hypothesis",{"statement":text(statement,2000),"scope":text(scope,1000)},expected_head)

    def revise(self,user_id,topic,statement,reason,*,expected_head):
        return self._append(user_id,topic,"revision",{"statement":text(statement,2000),"reason":text(reason,2000)},expected_head)

    def record_evidence(self,user_id,topic,report,*,expected_head):
        meta=evidence_metadata(report)
        return self._append(user_id,topic,"evidence",{"metadata":meta,"report":report},expected_head)

    def review(self,user_id,topic,decision,reason,*,expected_head):
        if decision not in ("retain_for_investigation","revise","reject"):raise ValueError("Invalid review decision")
        return self._append(user_id,topic,"review",{"decision":decision,"reason":text(reason,2000),
                                                    "external_reviewer_verified":False},expected_head)

    def audit(self,user_id,*,expected_head=None):
        with self.store.connect() as db:
            events,head,topics=self._history(db,user_id)
        if expected_head is not None and head!=expected_head:raise ValueError("External head does not match history")
        return {"protocol":VERSION,"head_sha256":head,"event_count":len(events),"topic_heads":topics,
                "chain_consistent":True,"external_head_matched":expected_head is not None,
                "authenticity_verified":False,"independent_validation":False}

    def history(self,user_id,topic=None):
        if topic is not None:identifier(topic)
        with self.store.connect() as db:events,head,topics=self._history(db,user_id)
        if topic is not None and topic not in topics:raise LookupError("Research topic unavailable")
        selected=events if topic is None else [e for e in events if e["topic"]==topic]
        return {"head_sha256":head,"events":selected,"eligible_for_training_export":False}

    def verify_evidence(self,user_id,event_sha256):
        with self.store.connect() as db:events,_,_=self._history(db,user_id)
        event=next((e for e in events if e["sha256"]==event_sha256 and e["kind"]=="evidence"),None)
        if event is None:raise LookupError("Research evidence unavailable")
        actual=evidence_metadata(event["payload"]["report"])
        if actual!=event["payload"]["metadata"]:raise RuntimeError("Evidence metadata mismatch")
        return {"event_sha256":event_sha256,"metadata":actual,"independent_validation":False,
                "eligible_for_teaching_as_fact":False}
