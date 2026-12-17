"""Conservative curriculum and paired evaluation primitives; never trains or promotes."""
from collections import Counter, defaultdict
from fractions import Fraction
from math import comb
import hashlib
import json
import random
from .athena_frontier_corpus import prepare, normalize

def curriculum(corrective, replay, *, heldout_prompts=(), heldout_families=(),
               seed=42, replay_fraction=0.25):
    if not 0<replay_fraction<1 or not corrective or not replay:
        raise ValueError("nonempty corrective and replay sets required")
    corrective=list(corrective)
    replay=list(replay)
    if any(r.split!="train" for r in corrective+replay):
        raise ValueError("training partition only")
    verified=prepare(corrective+replay,heldout_prompts=heldout_prompts,
        heldout_families=heldout_families)
    # Fixed bounded interleaving. Never silently duplicate replay rows.
    fraction=Fraction(str(replay_fraction))
    numerator=len(corrective)*fraction.numerator
    denominator=fraction.denominator-fraction.numerator
    required=(numerator+denominator-1)//denominator
    if required>len(replay):
        raise ValueError("insufficient distinct replay examples")
    rng=random.Random(seed)
    replay=list(replay)
    rng.shuffle(replay)
    replay=replay[:required]
    # Rotate domains within each increasing difficulty tier.
    tiers=defaultdict(lambda:defaultdict(list))
    for row in corrective:
        tiers[row.difficulty][row.domain].append(row)
    ordered=[]
    for difficulty,domains in sorted(tiers.items()):
        for rows in domains.values():
            rng.shuffle(rows)
        while any(domains.values()):
            for domain in sorted(domains):
                if domains[domain]:
                    ordered.append(domains[domain].pop())
    result=[]
    j=0
    for i,row in enumerate(ordered,1):
        result.append(row)
        while j<i*required//len(ordered):
            result.append(replay[j])
            j+=1
    return {"records":result,"corrective_count":len(ordered),"replay_count":required,
        "source_manifest":verified["manifest"],"training_authorized":False,
        "semantic_contamination_checked":False}

def paired_evaluation(baseline,candidate,*,independent_review=False,
        heldout_verified=False,rollback_verified=False,critical_failures=0,
        min_gain=.02,max_domain_regression=.01,alpha=.05):
    """Match item identities and use exact two-sided McNemar/binomial test.
    The significance calculation assumes independent item pairs; clustered templates
    violate this assumption and must be independently assessed.
    """
    if not 0<alpha<=.05 or not 0<min_gain<=1 or not 0<=max_domain_regression<1:
        raise ValueError("invalid thresholds")
    if type(critical_failures) is not int or critical_failures<0:
        raise ValueError("invalid critical failure count")
    def index(rows):
        result={}
        for row in rows:
            key=row["prompt_sha256"]
            if (not isinstance(key,str) or len(key)!=64 or
                any(c not in "0123456789abcdef" for c in key) or key in result):
                raise ValueError("invalid or duplicated item identity")
            if type(row["passed"]) is not bool or row.get("error_kind")=="inference_error":
                raise ValueError("incomplete inference")
            if not isinstance(row["domain"],str) or not row["domain"]:
                raise ValueError("missing domain")
            result[key]=row
        if not 30<=len(result)<=10000:
            raise ValueError("insufficient or oversized paired sample")
        return result
    a,b=index(baseline),index(candidate)
    if a.keys()!=b.keys():
        raise ValueError("different evaluation items")
    counts=defaultdict(Counter)
    for key,old in a.items():
        new=b[key]
        if old["domain"]!=new["domain"] or old["expected"]!=new["expected"]:
            raise ValueError("evaluation identity mismatch")
        c=counts[old["domain"]]
        c["n"]+=1
        c["before"]+=int(old["passed"])
        c["after"]+=int(new["passed"])
        c["gains"]+=int(not old["passed"] and new["passed"])
        c["losses"]+=int(old["passed"] and not new["passed"])
    gains=sum(c["gains"] for c in counts.values())
    losses=sum(c["losses"] for c in counts.values())
    discordant=gains+losses
    p= min(1.,float(Fraction(2*sum(comb(discordant,k) for k in range(min(gains,losses)+1)),2**discordant))) if discordant else 1.
    domains={d:dict(c,delta=(c["after"]-c["before"])/c["n"]) for d,c in counts.items()}
    macro=sum(c["delta"] for c in domains.values())/len(domains)
    eligible=(independent_review is True and heldout_verified is True and rollback_verified is True
        and critical_failures==0 and all(c["n"]>=30 for c in domains.values())
        and macro>=min_gain and all(c["delta"]>=-max_domain_regression for c in domains.values())
        and p<=alpha)
    return {"items":len(a),"domains":domains,"gains":gains,"losses":losses,
        "macro_gain":macro,"paired_p_value":p,"eligible_for_operator_review":eligible,
        "independence_assumed_not_proven":True,"automatic_release":False}

def generalization_gap(train_accuracy,heldout_accuracy,*,threshold=.15):
    """Heuristic signal, not proof of memorization."""
    if any(not 0<=v<=1 for v in (train_accuracy,heldout_accuracy,threshold)):
        raise ValueError("invalid accuracy")
    gap=train_accuracy-heldout_accuracy
    return {"gap":gap,"review_required":gap>=threshold,
        "memorization_proven":False}
