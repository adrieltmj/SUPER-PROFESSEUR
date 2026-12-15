"""Training-only replay and corpus coverage audit, no training or provisioning."""
from collections import Counter
from fractions import Fraction as F
from .sapiens_supremacy import combined
from .sapiens_replay_guard import prepare
from .sapiens_qualification import skeleton
from .math_tools import rational
from .science import digest

def coverage():
    rows,manifest=combined()
    train={(r["source"],r["family"],r["language"]) for r in rows["train"]}
    shapes={(r["language"],skeleton(r["prompt"])) for r in rows["train"]}
    result={}
    for split,items in rows.items():
        counts=Counter((r["source"],r["family"],r["language"]) for r in items)
        result[split]={"examples":len(items),"groups":[{"source":a,"family":b,"language":c,"count":v,"seen_in_train":(a,b,c) in train} for (a,b,c),v in sorted(counts.items())],
                       "unseen_family_language_examples":sum((r["source"],r["family"],r["language"]) not in train for r in items),
                       "unseen_numeric_mask_examples":sum((r["language"],skeleton(r["prompt"])) not in shapes for r in items)}
    data={"corpus_sha256":manifest["corpus_sha256"],"splits":result,"semantic_independence_proven":False,
          "synthetic_corpus":True,"human_review_completed":False}
    return data|{"report_sha256":digest(data)}

def replay_round(outputs,limit=128):
    report=prepare(outputs,limit)
    rows,manifest=combined()
    canonical={r["id"]:r for r in rows["train"]}
    selected=report["rows"]
    if any(r["id"] not in canonical or {k:v for k,v in r.items() if k!="purpose"}!=canonical[r["id"]] for r in selected):
        raise RuntimeError("Replay provenance mismatch")
    data={"corpus_sha256":manifest["corpus_sha256"],"replay":report,
          "selected_group_count":len({(r["source"],r["family"],r["language"]) for r in selected}),
          "requires_paired_retention_gate":True,"holdout_used_for_training":False,
          "private_memory_used_for_training":False,"training_started":False,"automatic_promotion":False}
    return data|{"report_sha256":digest(data)}

def experiment_budget(preset,hourly_rate,maximum_cost,seconds_per_update,seconds_per_generation,setup_minutes="15"):
    from .sapiens_staged_training import experiment_config
    cfg=experiment_config(preset,"cuda")
    rate,cap,step,generation,setup=map(rational,(hourly_rate,maximum_cost,seconds_per_update,seconds_per_generation,setup_minutes))
    if min(rate,cap,step,generation)<=0 or setup<0 or max(rate,cap,step,generation,setup)>100000:raise ValueError("Invalid estimated cost inputs")
    updates=27*cfg["stage_repeats"];cases=50 # 20 heldout plus 5 training-fit, before and after
    seconds=updates*step+cases*generation+setup*60
    cost=seconds*rate/3600;buffered=cost*F(5,4)
    data={"preset":preset,"optimizer_updates":updates,"generation_cases":cases,"estimated_seconds":str(seconds),
          "estimated_compute_usd":str(cost),"buffered_compute_usd":str(buffered),"within_declared_cap":buffered<=cap,
          "declared_cap_usd":str(cap),"provider_budget_enforced":False,"storage_network_tax_included":False,
          "operator_supplied_timings":True,"training_started":False}
    return data|{"report_sha256":digest(data)}
