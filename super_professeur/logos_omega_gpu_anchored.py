"""Final bounded pilot: diversified prompts with frozen-base KL anchoring.

No diagnostic, reserved or audit answer is a training target. The frozen
teacher is the original model, not either failed adapter.
"""
from collections import defaultdict,Counter
import random
from .logos_omega_data import dataset,protected_keys,LEVELS,recompute
from .logos_omega_foundation import DOMAINS,LANGS,digest,parse
from .logos_omega_rescore import tolerant

RECIPE_V3="anchored-v3"
LR_V3=2e-5
KL_WEIGHT=1.0
SEED=2026121304
SUFFIXES=(" Montre les étapes puis écris Réponse : valeur.",
          " Show the steps then write Answer: value.",
          " Explique les étapes et donne Réponse : valeur.",
          " Explain the steps and give Answer: value.")

def rewrite(row,mode):
    r=dict(row);p=r["prompt"]
    matches=[s for s in SUFFIXES if p.endswith(s)]
    if len(matches)!=1:raise ValueError("Unexpected training instruction")
    p=p[:-len(matches[0])]
    fr=r["language"]=="fr"
    if mode=="exact":
        r["prompt"]=p+(" Réponds uniquement par la valeur exacte avec son unité si nécessaire." if fr else " Reply only with the exact value and its unit if required.")
        r["chosen"]=recompute(r)
    elif mode=="worked":
        r["prompt"]=p+(" Montre brièvement le calcul, puis termine par Réponse : valeur exacte avec unité si nécessaire." if fr else " Show a short calculation, then end with Answer: exact value with unit if required.")
    else:raise ValueError("Unknown supervision mode")
    r["source_row_id"]=r["id"];r["supervision_mode"]=mode
    r["id"]=digest([r["source_row_id"],mode,r["prompt"],r["chosen"]])
    target=parse(recompute(r),r["topic"])
    if target is None or tolerant(r["chosen"],r["topic"])!=target:
        raise ValueError("Incorrect supervision")
    return r

def anchored_selection():
    rng=random.Random(SEED)
    groups=defaultdict(lambda:defaultdict(list))
    for r in dataset():groups[(r["topic"],r["language"],r["level"])][r["source"]].append(r)
    cells={(d,l,v) for d in DOMAINS for l in LANGS for v in LEVELS}
    if set(groups)!=cells:raise ValueError("Unexpected curriculum")
    pools={};seen=set(protected_keys())
    for key in sorted(cells):
        pool=[];sources=groups[key]
        if len(sources)!=2:raise ValueError("Unexpected source count")
        for source in sorted(sources):
            candidates=sorted(sources[source],key=lambda r:r["id"]);rng.shuffle(candidates)
            for mode in ("worked","exact"):
                row=next((r for r in candidates if r["canonical_problem_id"] not in seen),None)
                if row is None:raise ValueError("Insufficient distinct problems")
                seen.add(row["canonical_problem_id"]);pool.append(rewrite(row,mode))
        rng.shuffle(pool);pools[key]=pool
    rows=[]
    for cycle in range(4):
        lanes={d:sorted(k for k in cells if k[0]==d) for d in DOMAINS}
        for lane in lanes.values():rng.shuffle(lane)
        for b in range(6):
            order=list(DOMAINS);rng.shuffle(order)
            rows.extend(pools[lanes[d][b]][cycle] for d in order)
    if len(rows)!=144 or len({r["canonical_problem_id"] for r in rows})!=144:
        raise ValueError("Duplicate problems")
    if set(Counter((r["topic"],r["language"],r["level"],r["supervision_mode"]) for r in rows).values())!={2}:
        raise ValueError("Unbalanced modes")
    return {"rows":rows,"curriculum_sha256":digest(rows),"recipe":RECIPE_V3,
            "new_examples":144,"replay_examples":0,"training_performed":False,
            "reserved_used_for_selection":False,"audit_used_for_selection":False,
            "frozen_teacher_kl":True}

def supervised_kl(student_logits,teacher_logits,labels):
    """KL(teacher || student) on causal positions predicting supervised tokens."""
    import torch
    import torch.nn.functional as F
    mask=labels[:,1:]!=-100
    if not mask.any():raise ValueError("No supervised positions")
    s=student_logits[:,:-1,:][mask].float()
    t=teacher_logits[:,:-1,:][mask].detach().float()
    return F.kl_div(F.log_softmax(s,dim=-1),F.log_softmax(t,dim=-1),reduction="batchmean",log_target=True)
