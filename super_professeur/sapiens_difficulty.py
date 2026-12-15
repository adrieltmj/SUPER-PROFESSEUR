"""Deterministic V3 difficulty progression with interleaved rehearsal."""
import random
import re
from collections import Counter
from .sapiens_curriculum import digest
from .sapiens_curriculum_v3 import generate,VERSION
from .sapiens_indexed import quantities

SEED=2026121508
TIERS=("fundamental","intermediate","advanced")
# Proportions of each tier exposed in successive phases, not extra repeats.
WEIGHTS={"fundamental":(55,30,15),"intermediate":(25,50,25),"advanced":(10,30,60)}

def difficulty(row):
    expression=row["chosen"]
    operations=len(re.findall(r"[+*/-]",expression))
    used=set(re.findall(r"N[0-9]+",expression))
    unused=len(quantities(row["question"]))-len(used)
    if operations<1 or unused<0:raise ValueError("Invalid difficulty input")
    if operations>=3 or (operations>=2 and unused>=1):return "advanced"
    if operations>=2 or unused>=1:return "intermediate"
    return "fundamental"

def schedule(rows):
    """Return a permutation of the canonical 576 training rows and its manifest."""
    if rows!=generate()["train"]:raise ValueError("Schedule requires canonical V3 training")
    tiers={t:[] for t in TIERS}
    for i,row in enumerate(rows):tiers[difficulty(row)].append(i)
    rng=random.Random(SEED)
    phases=[[] for _ in range(3)]
    for tier,indices in tiers.items():
        rng.shuffle(indices)
        n=len(indices)
        w=WEIGHTS[tier]
        a=n*w[0]//100
        b=n*(w[0]+w[1])//100
        for stage,chunk in enumerate((indices[:a],indices[a:b],indices[b:])):
            phases[stage].extend(chunk)
    # Keep the first two phase boundaries aligned to full four-example batches.
    for i in range(2):
        rng.shuffle(phases[i])
        extra=len(phases[i])%4
        if extra:
            phases[i+1].extend(phases[i][-extra:])
            del phases[i][-extra:]
    rng.shuffle(phases[2])
    order=[i for phase in phases for i in phase]
    if sorted(order)!=list(range(len(rows))):raise RuntimeError("Invalid schedule permutation")
    stages=[]
    offset=0
    for i,phase in enumerate(phases):
        counts=Counter(difficulty(rows[j]) for j in phase)
        if not phase or any(counts[t]==0 for t in TIERS):raise RuntimeError("Missing tier rehearsal")
        stages.append({"phase":i+1,"start_step":offset//4+1,"end_step":(offset+len(phase))//4,
                       "examples":len(phase),"tiers":{t:counts[t] for t in TIERS},
                       "languages":dict(Counter(rows[j]["language"] for j in phase)),
                       "families":dict(Counter(rows[j]["family"] for j in phase))})
        offset+=len(phase)
    # Confirm the intended direction rather than assume rounding preserves it.
    first,last=stages[0],stages[-1]
    if first["tiers"]["fundamental"]*last["examples"]<=last["tiers"]["fundamental"]*first["examples"] or first["tiers"]["advanced"]*last["examples"]>=last["tiers"]["advanced"]*first["examples"]:
        raise RuntimeError("Difficulty progression not achieved")
    return order,{"version":VERSION,"seed":SEED,"stages":stages,
                  "order_sha256":digest([rows[i]["id"] for i in order]),
                  "examples":len(order),"repeated_examples":0,"evaluation_examples_used":0,
                  "difficulty_proxy":"expression operations and unused explicit quantities",
                  "adaptive":False,"training_performed":False}
