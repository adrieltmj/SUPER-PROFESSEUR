"""Matched bilingual V4 training: shared numerical roles and opposite signs.

Only newly generated training examples are admitted. No held-out question,
semantic role tuple from V4 validation, or diagnostic case may be reused.
"""
from collections import Counter
from fractions import Fraction
import random

from .sapiens_curriculum import digest
from .sapiens_curriculum_v4 import generate, validate, render, TEMPLATES
from .sapiens_curriculum_v3 import row
from .sapiens_v4_diagnostic import generate as diagnostics, rows as diagnostic_rows
from .sapiens_curriculum_v4 import v1,v2,v3

SEED=20261233
GROUPS=96
CONSISTENCY_WEIGHT=0.1
MARGIN=0.5
CONTRAST_WEIGHT=0.25


def build():
    original=generate()
    manifest=validate(original)
    diag=diagnostics()
    seen={r["question"] for g in (v1,v2,v3) for rs in g().values() for r in rs}
    seen.update(r["question"] for rs in original.values() for r in rs)
    seen.update(r["question"] for r in diagnostic_rows(diag))
    used={(r["family"],tuple(r["semantic_roles"][k] for k in ("a","b","c")))
          for rs in original.values() for r in rs if "semantic_roles" in r}
    used.update((g["family"],tuple(g["roles"])) for g in diag)
    rng=random.Random(SEED)
    groups=[]
    for family in ("product_adjust","share_adjust"):
        for variant in range(3):
            for magnitude,(lo,hi) in (("small",(5,30)),("large",(60,90))):
                accepted=0
                for _ in range(1000):
                    if accepted==8:break
                    if family=="product_adjust":
                        a,b=rng.randint(lo,hi),rng.randint(lo,hi)
                        c=rng.randint(1,min(a*b-1,hi))
                    else:
                        b=rng.randint(2,9)
                        portion=rng.randint(lo,hi)
                        a,c=b*portion,rng.randint(1,portion-1)
                    key=(family,(a,b,c))
                    if key in used:continue
                    roles={"a":a,"b":b,"c":c}
                    group_id=digest(["v4-bilingual",family,variant,magnitude,roles])
                    cases=[]
                    for lang in ("en","fr"):
                        templates=TEMPLATES[(family,lang)][variant]
                        for sign,template in zip((1,-1),templates):
                            q,vals,good,bad,expected=render(template,roles,family,sign)
                            case=row("train",family,lang,q,vals,good,bad,expected)
                            case.update(origin="original_synthetic_v4_bilingual",
                                        bilingual_id=group_id,variant=variant,magnitude=magnitude,
                                        semantic_roles=roles,sign=sign)
                            case["id"]=digest({k:v for k,v in case.items() if k!="id"})
                            cases.append(case)
                    if any(r["question"] in seen for r in cases):continue
                    for sign in (1,-1):
                        if len({Fraction(r["expected"]) for r in cases if r["sign"]==sign})!=1:
                            raise RuntimeError("Translation changes arithmetic")
                    if len({r["question"] for r in cases})!=4:raise RuntimeError("Duplicate bilingual question")
                    groups.append(cases)
                    used.add(key)
                    seen.update(r["question"] for r in cases)
                    accepted+=1
                if accepted!=8:raise RuntimeError("Bilingual sampling exhausted")
    if len(groups)!=GROUPS:raise RuntimeError("Wrong group count")
    return groups,{"parent_corpus_sha256":manifest["corpus_sha256"],
                   "bilingual_sha256":digest(groups),"groups":GROUPS,"rows":GROUPS*4,
                   "languages":dict(Counter(r["language"] for g in groups for r in g)),
                   "training_performed":False,"independent_semantic_review":False,
                   "automatic_promotion":False}


def canonical(groups):
    expected,manifest=build()
    if groups!=expected:raise ValueError("Only canonical bilingual training groups allowed")
    return manifest


def objective(torch,positive,negative):
    """Shape [group, language EN/FR, sign +/−]; match preference margins, not logits."""
    if positive.ndim!=3 or positive.shape[1:]!=(2,2) or positive.shape!=negative.shape or not positive.numel():
        raise ValueError("Expected complete bilingual contrast groups")
    if not torch.isfinite(positive).all() or not torch.isfinite(negative).all():
        raise ValueError("Nonfinite bilingual loss")
    margin=negative-positive
    sft=positive.mean()
    contrast=torch.relu(MARGIN-margin).mean()
    consistency=torch.nn.functional.smooth_l1_loss(margin[:,0,:],margin[:,1,:])
    return sft+CONTRAST_WEIGHT*contrast+CONSISTENCY_WEIGHT*consistency, sft, contrast, consistency
