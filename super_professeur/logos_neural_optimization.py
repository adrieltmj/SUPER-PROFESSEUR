"""LOGOS FRONTIER 21-25: preparation and objective primitives, not a trainer."""
import math
from dataclasses import dataclass
from .athena_frontier_corpus import prepare

def sft_records(rows, *, heldout_prompts=(), heldout_families=()):
    corpus=prepare(rows,heldout_prompts=heldout_prompts,heldout_families=heldout_families)
    train=corpus["partitions"]["train"]
    if not train:
        raise ValueError("empty training partition")
    return {"records":[{"messages":[{"role":"user","content":r["prompt"]},
                                     {"role":"assistant","content":r["answer"]}]} for r in train],
            "manifest":corpus["manifest"],"training_authorized":False}

def verified_rewards(candidates, expected, grader):
    """Operator-supplied deterministic grader; no reward from model self-rating."""
    if not 2<=len(candidates)<=32:
        raise ValueError("invalid group size")
    rewards=[]
    for candidate in candidates:
        if not isinstance(candidate,str) or len(candidate)>20000:
            raise ValueError("invalid candidate")
        result=grader(candidate,expected)
        if type(result) is not bool:
            raise ValueError("grader must return bool")
        rewards.append(float(result))
    return rewards

def group_advantages(rewards):
    """Group-relative standardized rewards; identical rewards yield zero signal."""
    if not 2<=len(rewards)<=32 or any(type(r) not in (int,float) or not math.isfinite(r) or not 0<=r<=1 for r in rewards):
        raise ValueError("invalid rewards")
    mean=sum(rewards)/len(rewards)
    scale=math.sqrt(sum((r-mean)**2 for r in rewards)/len(rewards))
    return [(r-mean)/max(scale,1e-8) for r in rewards]

def retention_mix(corrective,replay,*,replay_fraction=0.25):
    """Deterministic interleaving. Inputs must already be approved train-only rows."""
    if not corrective or not replay or not 0<replay_fraction<1:
        raise ValueError("invalid retention inputs")
    n=math.ceil(len(corrective)*replay_fraction/(1-replay_fraction))
    if n>len(replay):
        raise ValueError("insufficient unique replay examples")
    out=[]
    j=0
    for i,row in enumerate(corrective,1):
        out.append(row)
        target=i*n//len(corrective)
        while j<target:
            out.append(replay[j])
            j+=1
    return out

@dataclass(frozen=True)
class Score:
    passed: int
    total: int
    def rate(self):
        if type(self.passed) is not int or type(self.total) is not int or not 0<=self.passed<=self.total or self.total<30:
            raise ValueError("invalid or insufficient evaluation")
        return self.passed/self.total

def promotion_gate(baseline,candidate,*,independent_review=False,rollback_verified=False,
                   same_suite_verified=False,critical_failures=0,min_gain=0.02,max_regression=0.01):
    """Necessary checks, not a statistical significance test or frontier certification."""
    if not baseline or set(baseline)!=set(candidate):
        raise ValueError("unmatched domains")
    if not 0<min_gain<=1 or not 0<=max_regression<1 or type(critical_failures) is not int or critical_failures<0:
        raise ValueError("invalid thresholds")
    changes={}
    for key,old in baseline.items():
        new=candidate[key]
        if old.total!=new.total:
            raise ValueError("unmatched sample counts")
        changes[key]=new.rate()-old.rate()
    gain=sum(changes.values())/len(changes)
    eligible=(independent_review is True and rollback_verified is True and same_suite_verified is True
              and critical_failures==0 and gain>=min_gain and all(d>=-max_regression for d in changes.values()))
    return {"eligible_for_review":eligible,"macro_gain":gain,"domain_changes":changes,
            "statistical_significance_verified":False,"automatic_release":False,
            "frontier_capability_certified":False}
