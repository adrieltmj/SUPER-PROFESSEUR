"""OMEGA offline documentary evidence audit.

Verifies exact UTF-8 excerpt membership in supplied source snapshots.
No networking, no external authentication, no automatic knowledge admission.
"""
import hashlib
import re
from datetime import date
from urllib.parse import urlsplit
from .logos_omega_knowledge import normalize_claim, digest

MAX_SOURCE_BYTES=2*1024*1024
MAX_EVIDENCE=16

def check_evidence(claim,snapshot,*,captured_on,document_sha256):
    c=normalize_claim(claim)
    if type(snapshot) is not bytes or not 1<=len(snapshot)<=MAX_SOURCE_BYTES:
        raise ValueError("Invalid source snapshot")
    if not isinstance(document_sha256,str) or not re.fullmatch("[0-9a-f]{64}",document_sha256):
        raise ValueError("Invalid document hash")
    if hashlib.sha256(snapshot).hexdigest()!=document_sha256:
        raise ValueError("Document digest mismatch")
    if type(captured_on) is not str or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}",captured_on):
        raise ValueError("Invalid snapshot date")
    date.fromisoformat(captured_on)
    text=snapshot.decode("utf-8",errors="strict")
    offset=text.find(c["excerpt"])
    if offset<0:
        raise ValueError("Claim excerpt absent from source snapshot")
    host=urlsplit(c["source_url"]).hostname.lower().rstrip(".")
    record={"claim_sha256":digest(c),"document_sha256":document_sha256,
            "excerpt_sha256":c["source_sha256"],"source_url":c["source_url"],
            "host":host,"captured_on":captured_on,
            "character_offset":offset,"excerpt_length":len(c["excerpt"]),
            "snapshot_membership_verified":True,"source_authenticity_verified":False,
            "semantic_entailment_verified":False,"training_eligible":False}
    return {**record,"evidence_id":digest(record)}

def audit(items):
    """Each item pairs a claim with actual source bytes, not a self-reported score."""
    if type(items) is not list or not 1<=len(items)<=MAX_EVIDENCE:
        raise ValueError("Invalid evidence batch")
    evidence=[];claims=[]
    for item in items:
        if type(item) is not dict or set(item)!={"claim","snapshot","captured_on","document_sha256"}:
            raise ValueError("Invalid evidence item")
        c=normalize_claim(item["claim"])
        evidence.append(check_evidence(c,item["snapshot"],captured_on=item["captured_on"],
                                       document_sha256=item["document_sha256"]))
        claims.append(c)
    key={(c["concept"],c["claim_key"],c["language"]) for c in claims}
    if len(key)!=1:
        raise ValueError("Evidence must address the same scoped claim")
    if len({e["evidence_id"] for e in evidence})!=len(evidence):
        raise ValueError("Duplicate evidence")
    variants={c["statement"] for c in claims}
    documents={e["document_sha256"] for e in evidence}
    hosts={e["host"] for e in evidence}
    return {"evidence":evidence,"unique_documents":len(documents),"distinct_hosts":len(hosts),
            "possible_conflict":len(variants)>1,
            "literal_agreement":len(variants)==1,
            "multiple_distinct_snapshots":len(documents)>=2 and len(hosts)>=2,
            "independent_sources_verified":False,"truth_verified":False,
            "requires_expert_review":True,"training_eligible":False,
            "trusted_retrieval":False}
