"""V4 retention-aware rehearsal plan; no optimizer or evaluation data."""
import random
from collections import Counter, defaultdict
from .sapiens_curriculum import digest, generate as v1
from .sapiens_curriculum_v2 import generate as v2
from .sapiens_curriculum_v3 import generate as v3, VERSION as V3
from .sapiens_v3_evaluation import suites
from .sapiens_multidisciplinary import generate as direct_eval
from .sapiens_multidisciplinary_training import direct_rows
from .sapiens_v4_balanced import generate as balanced, normalize
from .sapiens_v4_science import generate as science
from .sapiens_v4_semantic import generate as semantic
from .sapiens_v4_compositional import generate as compositional
from .sapiens_v4_reformulations import generate as reformulations

SEED=2026121516
NEW_SOURCES=("balanced","science","semantic","compositional","reformulations")
OLD_SOURCES=("v1","v2","v3","direct_v3")

def stratified(rows, count, rng):
    buckets=defaultdict(list)
    for r in rows:buckets[r["family"],r["language"]].append(r)
    out=[]
    for key in sorted(buckets):
        if len(buckets[key])<count:raise ValueError("Insufficient rehearsal examples")
        out.extend(rng.sample(buckets[key],count))
    return out

def rehearsal():
    rng=random.Random(SEED)
    old=v1()["train"]
    expanded=v2()["train"]
    old_ids={r["id"] for r in old}
    original=stratified(old,4,rng) # 48
    additional=stratified([r for r in expanded if r["id"] not in old_ids],6,rng) # 48
    groups=defaultdict(lambda:defaultdict(list))
    for r in v3()["train"]:
        if r.get("origin")==V3:groups[r["family"],r["language"]][r["group"]].append(r)
    contrastive=[]
    for key,group in sorted(groups.items()):
        for ident in rng.sample(sorted(group),2):
            if len(group[ident])!=3:raise ValueError("Incomplete V3 group")
            contrastive.extend(group[ident])
    direct=stratified(direct_rows(),4,rng) # 40
    # Preserve YES and NO in each conceptual domain/language, explicitly.
    full=direct_rows()
    for family in ("logic","pedagogy","uncertainty"):
        for lang in ("en","fr"):
            direct=[r for r in direct if (r["family"],r["language"])!=(family,lang)]
            for answer in ("YES","NO"):
                bucket=[r for r in full if r["family"]==family and r["language"]==lang and r["chosen"]==answer]
                direct.extend(rng.sample(bucket,2))
    result=dict(zip(OLD_SOURCES,(original,additional,contrastive,direct)))
    if {k:len(v) for k,v in result.items()}!={"v1":48,"v2":48,"v3":48,"direct_v3":40}:
        raise ValueError("Wrong rehearsal allocation")
    return result

def corpus():
    sources=dict(zip(NEW_SOURCES,(balanced(),science(),semantic(),compositional(),reformulations())))
    sources.update(rehearsal())
    expected=dict(zip(NEW_SOURCES,(144,216,96,96,96)))
    expected.update({"v1":48,"v2":48,"v3":48,"direct_v3":40})
    if {k:len(v) for k,v in sources.items()}!=expected:raise ValueError("Invalid source counts")
    held={normalize(r["prompt"]) for gen in (v1,v2,v3) for k,v in gen().items() if k!="train" for r in v}
    held.update(normalize(r["prompt"]) for group in suites().values() for r in group)
    held.update(normalize(r["prompt"]) for r in direct_eval()[0])
    rows=[r for group in sources.values() for r in group]
    if len(rows)!=832 or len({r["id"] for r in rows})!=832 or len({normalize(r["prompt"]) for r in rows})!=832:
        raise ValueError("Rehearsal or training duplication")
    if any(r.get("split")!="train" or normalize(r["prompt"]) in held for r in rows):raise ValueError("Held-out example in rehearsal")
    return sources

def plan():
    """Distribute 184 rehearsal rows over 208 batches; no row is repeated."""
    sources=corpus()
    rng=random.Random(SEED+1)
    old=[(k,r) for k in OLD_SOURCES for r in sources[k]]
    new=[(k,r) for k in NEW_SOURCES for r in sources[k]]
    rng.shuffle(old);rng.shuffle(new)
    batches=[]
    # Spread the 24 all-new batches uniformly over the full epoch.
    for i in range(208):
        rehearsal_slot=((i+1)*184)//208>(i*184)//208
        batch=[old.pop()] if rehearsal_slot else []
        batch.extend(new.pop() for _ in range(4-len(batch)))
        rng.shuffle(batch)
        batches.append([{"source":k,"id":r["id"]} for k,r in batch])
    if old or new:raise ValueError("Incomplete training schedule")
    return batches

def validate(batches):
    if batches!=plan():raise ValueError("Noncanonical rehearsal schedule")
    sources=corpus()
    expected={(k,r["id"]) for k,rows in sources.items() for r in rows}
    flat=[(r["source"],r["id"]) for batch in batches for r in batch]
    if len(batches)!=208 or any(len(b)!=4 for b in batches) or len(flat)!=832 or len(set(flat))!=832 or set(flat)!=expected:
        raise ValueError("Invalid schedule coverage")
    slots=[sum(r["source"] in OLD_SOURCES for r in b) for b in batches]
    if Counter(slots)!={1:184,0:24} or any(a==b==0 for a,b in zip(slots,slots[1:])):
        raise ValueError("Unbalanced rehearsal spacing")
    return {"examples":832,"new_examples":648,"rehearsal_examples":184,
            "planned_batches":208,"batch_size":4,"batches_with_rehearsal":184,
            "source_counts":{k:len(v) for k,v in sources.items()},
            "schedule_sha256":digest(batches),"corpus_sha256":digest(sources),
            "exact_heldout_prompt_overlap":0,"training_performed":False,
            "retention_improvement_verified":False,"independent_validation":False}

if __name__=="__main__":
    import json
    print(json.dumps(validate(plan()),indent=2))
