"""Controlled knowledge organization; never certifies evidence or authorizes training."""
import hashlib
import json
import re
import unicodedata

_DOMAINS={
 "mathematics":("algebra","theorem","geometry","calculus","mathematics","algèbre","théorème"),
 "physics":("physics","energy","quantum","mechanics","physique","énergie","quantique"),
 "chemistry":("chemistry","molecule","reaction","chimie","molécule"),
 "biology":("biology","genome","cell","biologie","cellule"),
 "computing":("algorithm","software","computer","algorithme","logiciel"),
 "astronomy":("astronomy","galaxy","stellar","astronomie","galaxie"),
 "engineering":("engineering","design","simulation","ingénierie"),
 "statistics":("statistics","regression","probability","statistique","probabilité"),
}

def _text(value,limit=4000):
    if not isinstance(value,str) or not 1<=len(value.strip())<=limit:
        raise ValueError("invalid text")
    return unicodedata.normalize("NFKC",value).strip()

def _canonical(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False)

def _hash(value):
    return hashlib.sha256(_canonical(value).encode()).hexdigest()

def _normalized(value):
    return " ".join(re.findall(r"\w+",_text(value).casefold()))

def classify_knowledge(text):
    words=set(_normalized(text).split())
    scores={d:sum(w in words for w in keys) for d,keys in _DOMAINS.items()}
    matched=sorted((d for d in scores if scores[d]),key=lambda d:(-scores[d],d))
    return {"domains":matched or ["unclassified"],"keyword_scores":scores,
            "method":"keyword_heuristic","classification_verified":False}

def deduplicate_knowledge(records):
    if not isinstance(records,list) or not 1<=len(records)<=500:
        raise ValueError("invalid records")
    groups={}
    ids=set()
    for row in records:
        if not isinstance(row,dict) or set(row)!={"id","claim"}:
            raise ValueError("invalid record")
        ident=_text(row["id"],200)
        if ident in ids:
            raise ValueError("duplicate identifier")
        ids.add(ident)
        normalized=_normalized(row["claim"])
        if not normalized:
            raise ValueError("empty normalized claim")
        groups.setdefault(normalized,[]).append(ident)
    return {"groups":[{"fingerprint":_hash(k),"ids":sorted(v)} for k,v in sorted(groups.items())],
            "exact_normalized_duplicates":sum(len(v)-1 for v in groups.values()),
            "semantic_equivalence_verified":False}

def evidence_check(evidence):
    if not isinstance(evidence,dict) or set(evidence)!={"source_id","method","sample_description","limitations","reproduction_reference"}:
        raise ValueError("invalid evidence fields")
    present={}
    for k,v in evidence.items():
        if v is None or v=="":
            present[k]=False
        else:
            present[k]=bool(_text(v))
    missing=sorted(k for k,v in present.items() if not v)
    return {"metadata_complete":not missing,"missing_fields":missing,
            "review_status":"pending_independent_review","evidence_quality_verified":False}

def learning_path(topics):
    if not isinstance(topics,list) or not 1<=len(topics)<=100:
        raise ValueError("invalid topics")
    deps={}
    for row in topics:
        if not isinstance(row,dict) or set(row)!={"id","prerequisites"}:
            raise ValueError("invalid topic")
        ident=_text(row["id"],200)
        p=row["prerequisites"]
        if ident in deps or not isinstance(p,list) or len(p)>100:
            raise ValueError("invalid prerequisites")
        deps[ident]=set(_text(x,200) for x in p)
    if any(p-set(deps) for p in deps.values()):
        raise ValueError("unknown prerequisite")
    remaining=set(deps)
    ordered=[]
    while remaining:
        ready=sorted(k for k in remaining if not deps[k]&remaining)
        if not ready:
            raise ValueError("cyclic prerequisites")
        ordered.extend(ready)
        remaining.difference_update(ready)
    return {"ordered_topics":ordered,"pedagogical_effectiveness_verified":False}

def consolidate_candidates(candidates):
    if not isinstance(candidates,list) or not 1<=len(candidates)<=500:
        raise ValueError("invalid candidates")
    ids=set()
    manifest=[]
    for row in candidates:
        if not isinstance(row,dict) or set(row)!={"id","claim","source_id","rights_reference"}:
            raise ValueError("invalid candidate")
        item={k:_text(v,200 if k in ("id","source_id") else 4000) for k,v in row.items()}
        if item["id"] in ids:
            raise ValueError("duplicate candidate")
        ids.add(item["id"])
        manifest.append({"id":item["id"],"candidate_sha256":_hash(item),"status":"quarantined_pending_review"})
    manifest.sort(key=lambda x:x["id"])
    return {"manifest":manifest,"manifest_sha256":_hash(manifest),"count":len(manifest),
            "rights_verified":False,"claims_verified":False,"training_authorized":False}
