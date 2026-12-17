"""ATHENA FRONTIER 16-20: conservative corpus intake, not a trained model."""
from dataclasses import dataclass, asdict
from collections import Counter
import hashlib
import json
import unicodedata
import re

DOMAINS=frozenset({"logic","math","science","causal","abstract","planning","pedagogy","coding"})
SPLITS=frozenset({"train","validation","test"})

@dataclass(frozen=True)
class Example:
    prompt: str
    answer: str
    domain: str
    difficulty: int
    family: str
    source: str
    rights: str
    reviewer: str
    split: str

def normalize(text):
    return " ".join(unicodedata.normalize("NFKC",text).casefold().split())

def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def validate(row):
    if not isinstance(row,Example):
        raise ValueError("expected Example")
    for key,limit in (("prompt",8000),("answer",16000),("source",1000),("reviewer",200)):
        value=getattr(row,key)
        if not isinstance(value,str) or not 1<=len(value.strip())<=limit:
            raise ValueError("invalid "+key)
    if row.domain not in DOMAINS or row.split not in SPLITS:
        raise ValueError("invalid domain or split")
    if type(row.difficulty) is not int or not 1<=row.difficulty<=5:
        raise ValueError("invalid difficulty")
    if not isinstance(row.family,str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,99}",row.family):
        raise ValueError("invalid canonical family")
    if row.rights not in {"original","public-domain","licensed-approved"}:
        raise ValueError("rights not approved")
    # Reviewer and rights are declared metadata, not independently authenticated.
    return row

def prepare(rows, *, heldout_prompts=(), heldout_families=()):
    """All input is operator-supplied. Fail closed on cross-split overlap.
    Supply external benchmark fingerprints/families before preparing training data.
    Does not guarantee semantic deduplication or absence of contamination.
    """
    families={f:"external" for f in heldout_families}
    fingerprints={digest(normalize(p)):"external" for p in heldout_prompts}
    seen=set()
    partitions={s:[] for s in sorted(SPLITS)}
    counts=Counter()
    for index,row in enumerate(rows):
        if index>=100000:
            raise ValueError("corpus size exceeds bound")
        validate(row)
        fp=digest(normalize(row.prompt))
        if row.family in families and families[row.family]!=row.split:
            raise ValueError("cross-split family overlap")
        if fp in fingerprints and fingerprints[fp]!=row.split:
            raise ValueError("cross-split prompt overlap")
        if fp in seen:
            raise ValueError("duplicate normalized prompt")
        families[row.family]=row.split
        fingerprints[fp]=row.split
        seen.add(fp)
        record=asdict(row)
        record["prompt_sha256"]=fp
        partitions[row.split].append(record)
        counts[(row.split,row.domain,row.difficulty)]+=1
    for split in partitions:
        partitions[split].sort(key=lambda r:(r["difficulty"],r["domain"],r["prompt_sha256"]))
    manifest={s:{"count":len(v),"sha256":digest(json.dumps(v,sort_keys=True,ensure_ascii=False,separators=(",",":")))} for s,v in partitions.items()}
    return {"partitions":partitions,"manifest":manifest,
            "coverage":[dict(split=s,domain=d,difficulty=k,count=n) for (s,d,k),n in sorted(counts.items())],
            "semantic_contamination_checked":False,"reviewer_authenticated":False,
            "training_authorized":False}
