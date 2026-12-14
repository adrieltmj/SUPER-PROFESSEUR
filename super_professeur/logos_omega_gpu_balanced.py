"""Second, predeclared 7B recipe: stratified interleaving and lower LR.

Does not consume reserved answers, select checkpoints, or provision GPUs.
The previous failed adapter is never used as initialization.
"""
from collections import defaultdict,Counter
import random
from .logos_omega_data import dataset,protected_keys,LEVELS
from .logos_omega_foundation import DOMAINS,LANGS,digest

from .logos_omega_gpu_anchored import anchored_selection,RECIPE_V3,LR_V3,KL_WEIGHT

RECIPE="balanced-v2"
LR=2e-5
SEED=2026121303

def balanced_selection():
    groups=defaultdict(list)
    for row in dataset():
        groups[(row["topic"],row["language"],row["level"])].append(row)
    cells={(d,l,v) for d in DOMAINS for l in LANGS for v in LEVELS}
    if set(groups)!=cells or len(cells)!=36:
        raise ValueError("Unexpected curriculum cells")
    rng=random.Random(SEED)
    pools={}
    for key in sorted(cells):
        sources=defaultdict(list)
        for row in groups[key]:
            sources[row["source"]].append(row)
        if len(sources)<2:raise ValueError("Insufficient curriculum diversity")
        choices=[]
        for source in sorted(sources):
            pool=sorted(sources[source],key=lambda r:r["id"])
            choices.append(rng.choice(pool))
        pools[key]=choices[:2]
    # Each 36-example pass sees all cells once. Rotate domains within
    # each six-example block, rather than training contiguous domains.
    rows=[]
    for epoch in range(2):
        lanes={}
        for domain in DOMAINS:
            keys=sorted(k for k in cells if k[0]==domain)
            rng.shuffle(keys);lanes[domain]=keys
        for block in range(6):
            order=list(DOMAINS);rng.shuffle(order)
            rows.extend(pools[lanes[d][block]][epoch] for d in order)
    if len(rows)!=72 or len({r["id"] for r in rows})!=72:
        raise RuntimeError("Duplicate training row")
    if Counter((r["topic"],r["language"],r["level"]) for r in rows)!=dict.fromkeys(cells,2):
        raise RuntimeError("Unbalanced training rows")
    excluded=protected_keys()
    if any(r["split"]!="train" or r["canonical_problem_id"] in excluded for r in rows):
        raise RuntimeError("Evaluation overlap")
    return {"rows":rows,"curriculum_sha256":digest(rows),"recipe":RECIPE,
            "new_examples":72,"replay_examples":0,"training_performed":False,
            "reserved_used_for_selection":False,"audit_used_for_selection":False}

def recipe_config(recipe):
    if recipe=="original-v1":return {"learning_rate":1e-4,"rank":8,"epochs":1}
    if recipe==RECIPE:return {"learning_rate":LR,"rank":8,"epochs":1}
    if recipe==RECIPE_V3:return {"learning_rate":LR_V3,"rank":8,"epochs":1,"kl_weight":KL_WEIGHT}
    raise ValueError("Unknown recipe")

def select_recipe(recipe,original):
    recipe_config(recipe)
    if recipe==RECIPE:return balanced_selection()
    if recipe==RECIPE_V3:return anchored_selection()
    return original
