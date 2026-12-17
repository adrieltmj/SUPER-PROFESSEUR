"""Operator-supplied scientific knowledge index, not an autonomous fact checker."""
from dataclasses import dataclass, asdict
from collections import defaultdict
import hashlib
import json
import re
from .athena_frontier_corpus import normalize

DISCIPLINES=frozenset({"mathematics","physics","chemistry","biology","computing","engineering","earth_science","statistics"})
RELATIONS=frozenset({"prerequisite","application","analogy","contradicts"})

@dataclass(frozen=True)
class Knowledge:
    ident: str
    discipline: str
    topic: str
    claim: str
    source: str
    source_sha256: str
    difficulty: int
    rights: str
    status: str="hypothesis"

@dataclass(frozen=True)
class Relation:
    source: str
    target: str
    kind: str

def _validate(row):
    if not isinstance(row,Knowledge) or not re.fullmatch(r"[a-z0-9_-]{1,80}",row.ident):
        raise ValueError("invalid knowledge identity")
    if row.discipline not in DISCIPLINES or type(row.difficulty) is not int or not 1<=row.difficulty<=5:
        raise ValueError("invalid classification")
    for v,limit in ((row.topic,200),(row.claim,4000),(row.source,1000)):
        if not isinstance(v,str) or not 1<=len(v.strip())<=limit:
            raise ValueError("invalid knowledge metadata")
    if not re.fullmatch(r"[0-9a-f]{64}",row.source_sha256):
        raise ValueError("source fingerprint required")
    if row.rights not in {"original","public-domain","licensed-approved"}:
        raise ValueError("rights not approved")
    if row.status not in {"hypothesis","supported","rejected"}:
        raise ValueError("invalid evidence status")

def build_index(records,relations=()):
    records=list(records)
    relations=list(relations)
    if not 1<=len(records)<=2000 or len(relations)>10000:
        raise ValueError("index exceeds bounds")
    nodes={}
    fingerprints=set()
    for row in records:
        _validate(row)
        fp=(row.discipline,normalize(row.claim))
        if row.ident in nodes or fp in fingerprints:
            raise ValueError("duplicate knowledge")
        nodes[row.ident]=row
        fingerprints.add(fp)
    prerequisites=defaultdict(list)
    conflicts=set()
    edges=set()
    for edge in relations:
        if not isinstance(edge,Relation) or edge.kind not in RELATIONS or edge.source not in nodes or edge.target not in nodes or edge.source==edge.target:
            raise ValueError("invalid relationship")
        key=(edge.source,edge.target,edge.kind)
        if key in edges:
            raise ValueError("duplicate relationship")
        edges.add(key)
        if edge.kind=="prerequisite":
            prerequisites[edge.target].append(edge.source)
        elif edge.kind=="contradicts":
            conflicts.update((edge.source,edge.target))
    # Iterative topological sort, avoiding recursion limits.
    pending={k:len(prerequisites[k]) for k in nodes}
    successors=defaultdict(list)
    for target,parents in prerequisites.items():
        for parent in parents:
            successors[parent].append(target)
    ready=sorted(k for k,v in pending.items() if v==0)
    order=[]
    while ready:
        node=ready.pop()
        order.append(node)
        for target in successors[node]:
            pending[target]-=1
            if pending[target]==0:
                ready.append(target)
    if len(order)!=len(nodes):
        raise ValueError("cyclic prerequisites")
    payload={"records":[asdict(nodes[k]) for k in sorted(nodes)],"relations":[list(e) for e in sorted(edges)]}
    raw=json.dumps(payload,sort_keys=True,ensure_ascii=False,separators=(",",":"))
    return {**payload,"order":order,"conflicts":sorted(conflicts),
        "sha256":hashlib.sha256(raw.encode()).hexdigest(),
        "source_authenticity_verified":False,"semantic_contradictions_checked":False}

def verify_source(record,content):
    _validate(record)
    if not isinstance(content,bytes) or len(content)>16_000_000:
        raise ValueError("bounded source bytes required")
    return {"integrity_matches":hashlib.sha256(content).hexdigest()==record.source_sha256,
            "source_authenticity_verified":False,"claim_verified":False}

def lesson_plan(index,target,*,mastered=(),level=1):
    if type(level) is not int or not 1<=level<=5:
        raise ValueError("invalid learner level")
    nodes={r["ident"]:r for r in index["records"]}
    if target not in nodes:
        raise ValueError("unknown topic")
    mastered=set(mastered)
    if not mastered<=nodes.keys():
        raise ValueError("unknown mastered topic")
    parents=defaultdict(list)
    for source,destination,kind in index["relations"]:
        if kind=="prerequisite":
            parents[destination].append(source)
    needed=set()
    stack=[target]
    while stack:
        k=stack.pop()
        if k not in needed:
            needed.add(k)
            stack.extend(parents[k])
    steps=[]
    for k in index["order"]:
        if k not in needed or k in mastered:
            continue
        row=nodes[k]
        blocked=k in index["conflicts"] or row["status"]=="rejected"
        steps.append({"ident":k,"topic":row["topic"],"discipline":row["discipline"],
            "activity":"review_conflict" if blocked else ("guided_foundations" if row["difficulty"]>level else "practice_and_explain"),
            "source":row["source"],"claim_status":row["status"],"teaching_as_fact_authorized":False})
    return {"steps":steps,"target":target,"learner_level":level,"independent_review_required":True}
