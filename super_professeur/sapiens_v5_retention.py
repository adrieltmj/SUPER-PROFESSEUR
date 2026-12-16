"""V5 stage 02: stronger, balanced rehearsal; no optimizer or promotion."""
import random
from collections import Counter,defaultdict
from .sapiens_curriculum import digest
from .sapiens_curriculum_v3 import VERSION as V3
from .sapiens_v4_cache import canonical,v1,v2,v3,direct_rows,direct_eval,suites
from .sapiens_v4_rehearsal import corpus as v4_corpus,stratified
from .sapiens_v4_evidence import generate as v4_evidence
from .sapiens_v4_balanced import normalize

SEED=2026121602
COUNTS={"v1":96,"v2":96,"v3":96,"direct_v3":80}
TOTAL=368

@canonical
def reserved_prompts():
    held={normalize(r["prompt"]) for gen in (v1,v2,v3) for split,rows in gen().items() if split!="train" for r in rows}
    held.update(normalize(r["prompt"]) for rows in suites().values() for r in rows)
    held.update(normalize(r["prompt"]) for r in direct_eval()[0])
    held.update(normalize(r["prompt"]) for rows in v4_evidence(v4_corpus()).values() for r in rows)
    return held

@canonical
def anchors():
    rng=random.Random(SEED)
    old=v1()["train"]
    old_ids={r["id"] for r in old}
    extra=[r for r in v2()["train"] if r["id"] not in old_ids]
    grouped=defaultdict(lambda:defaultdict(list))
    for row in v3()["train"]:
        if row.get("origin")==V3:
            grouped[row["family"],row["language"]][row["group"]].append(row)
    contrastive=[]
    for key,groups in sorted(grouped.items()):
        for g in rng.sample(sorted(groups),4):
            rows=groups[g]
            if len(rows)!=3 or len({r["id"] for r in rows})!=3:raise ValueError("Incomplete contrastive group")
            contrastive.extend(rows)
    sources={"v1":stratified(old,8,rng),"v2":stratified(extra,12,rng),
             "v3":contrastive,"direct_v3":direct_rows()}
    if {k:len(v) for k,v in sources.items()}!=COUNTS:raise ValueError("Wrong anchor budget")
    rows=[r for group in sources.values() for r in group]
    prompts=[normalize(r["prompt"]) for r in rows]
    if len({r["id"] for r in rows})!=TOTAL or len(set(prompts))!=TOTAL or set(prompts)&reserved_prompts() or any(r.get("split")!="train" for r in rows):
        raise ValueError("Invalid anchor provenance or heldout overlap")
    direct=Counter((r["family"],r["language"],r["chosen"]) for r in sources["direct_v3"])
    for family in ("logic","pedagogy","uncertainty"):
        for lang in ("en","fr"):
            if direct[family,lang,"YES"]!=4 or direct[family,lang,"NO"]!=4:raise ValueError("Unbalanced direct anchors")
    return sources

@canonical
def anchor_pairs():
    """Round-robin source coverage; every pair uses distinct legacy sources."""
    rng=random.Random(SEED+1)
    pools={k:list(rows) for k,rows in anchors().items()}
    for rows in pools.values():rng.shuffle(rows)
    stream=[]
    while any(pools.values()):
        for k,rows in pools.items():
            if rows:stream.append({"source":k,"id":rows.pop()["id"]})
    pairs=[stream[i:i+2] for i in range(0,TOTAL,2)]
    if len(pairs)!=184 or any(a["source"]==b["source"] for a,b in pairs):raise ValueError("Unbalanced replay pairs")
    return pairs

def validate(pairs):
    if pairs!=anchor_pairs():raise ValueError("Noncanonical replay order")
    sources=anchors()
    expected={(k,r["id"]) for k,rows in sources.items() for r in rows}
    seen=[(r["source"],r["id"]) for pair in pairs for r in pair]
    if len(seen)!=TOTAL or set(seen)!=expected or len(set(seen))!=TOTAL:raise ValueError("Replay coverage mismatch")
    return {"anchors":TOTAL,"source_counts":COUNTS.copy(),"protected_batches":184,
            "anchors_per_batch":2,"planned_new_examples":368,"planned_total_examples":736,
            "planned_rehearsal_fraction":"1/2","anchor_sha256":digest(sources),"pairs_sha256":digest(pairs),
            "exact_reserved_prompt_overlap":0,"training_performed":False,
            "retention_improvement_verified":False,"release_ready":False}

if __name__=="__main__":
    import json
    print(json.dumps(validate(anchor_pairs()),indent=2))
