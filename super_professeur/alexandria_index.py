"""Version-bound, operator-local persistent dense index, no model download."""
import json
import math
import re
from pathlib import Path
from .science import canonical,digest
from .prometheus_neural_index import unit
from .prometheus_documents import passages

MAX_BYTES=16*1024**2
MAX_PASSAGES=128

def identity(value):
    if not isinstance(value,str) or not re.fullmatch("[0-9a-f]{64}",value):
        raise ValueError("Declared encoder fingerprint required")
    return value

def snapshot(knowledge):
    docs=sorted((d for d in knowledge.latest() if d.status!="rejected"),key=lambda d:d.id)
    fingerprint=digest([d.public() for d in docs])
    items=[]
    for d in docs:
        for start,end,excerpt in passages(d.body):
            if len(items)>=MAX_PASSAGES:raise ValueError("Index exceeds 128 passages; select a smaller library")
            items.append({"id":d.id,"revision":d.revision,"document_sha256":d.digest,
                          "title":d.title,"domain":d.domain,"source":d.source,"status":d.status,
                          "start":start,"end":end,"excerpt":excerpt})
    return fingerprint,items

def build(knowledge,encoder,encoder_sha256,destination,*,allow_compute=False):
    if allow_compute is not True:raise ValueError("Explicit local indexing authorization required")
    identity(encoder_sha256);fingerprint,items=snapshot(knowledge)
    if not items:raise ValueError("Empty library")
    vectors=[];dimension=None
    for offset in range(0,len(items),8):
        batch=items[offset:offset+8];raw=encoder([r["excerpt"] for r in batch])
        if len(raw)!=len(batch):raise ValueError("Embedding count mismatch")
        for value in raw:
            v=unit(value)
            if dimension is None:dimension=len(v)
            if len(v)!=dimension:raise ValueError("Embedding dimension mismatch")
            vectors.append(v)
    if snapshot(knowledge)[0]!=fingerprint:raise ValueError("Library changed during indexing")
    data={"version":"alexandria-dense-v1","library_sha256":fingerprint,"encoder_sha256_declared":encoder_sha256,
          "dimension":dimension,"items":items,"vectors":vectors}
    package=data|{"index_sha256":digest(data)}
    raw=canonical(package).encode()
    if len(raw)>MAX_BYTES:raise ValueError("Index exceeds storage budget")
    path=Path(destination)
    with path.open("xb") as f:f.write(raw)
    return {"index_sha256":package["index_sha256"],"passages":len(items),"dimension":dimension,
            "encoder_identity_independently_verified":False,"semantic_quality_certified":False,"scientific_claim_verified":False}

def search(knowledge,encoder,encoder_sha256,index_path,query,limit=10,*,allow_compute=False):
    if allow_compute is not True:raise ValueError("Explicit local embedding authorization required")
    identity(encoder_sha256)
    if not isinstance(query,str) or not query.strip() or len(query)>300 or type(limit) is not int or not 1<=limit<=20:raise ValueError("Invalid query")
    p=Path(index_path)
    if p.is_symlink() or not p.is_file():raise ValueError("Trusted regular index required")
    with p.open("rb") as f:raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError("Index exceeds storage budget")
    data=json.loads(raw)
    if not isinstance(data,dict) or set(data)!={"version","library_sha256","encoder_sha256_declared","dimension","items","vectors","index_sha256"}:
        raise ValueError("Invalid index schema")
    checksum=data.pop("index_sha256")
    if checksum!=digest(data) or data["version"]!="alexandria-dense-v1" or data["encoder_sha256_declared"]!=encoder_sha256:raise ValueError("Index identity mismatch")
    fingerprint,items=snapshot(knowledge)
    if data["library_sha256"]!=fingerprint or data["items"]!=items:raise ValueError("Stale index; rebuild required")
    if not isinstance(data["vectors"],list) or len(data["vectors"])!=len(items):raise ValueError("Vector count mismatch")
    encoded=encoder([query])
    if len(encoded)!=1:raise ValueError("Query embedding count mismatch")
    q=unit(encoded[0])
    if len(q)!=data["dimension"]:raise ValueError("Dimension mismatch")
    result=[]
    for r,vector in zip(items,data["vectors"]):
        v=unit(vector)
        if len(v)!=len(q):raise ValueError("Dimension mismatch")
        score=max(-1.,min(1.,math.fsum(a*b for a,b in zip(q,v))))
        result.append(r|{"cosine":round(score,8),"eligible_as_verified_teaching":False})
    return {"results":sorted(result,key=lambda r:(-r["cosine"],r["id"],r["start"]))[:limit],
            "index_sha256":checksum,"scientific_claim_verified":False,"semantic_quality_certified":False,
            "encoder_identity_independently_verified":False}
