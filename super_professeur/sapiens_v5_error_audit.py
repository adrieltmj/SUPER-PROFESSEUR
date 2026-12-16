"""V5 stage 01: regrade actual V4 development evidence, never train on it."""
import argparse
import hashlib
import json
import math
from collections import Counter,defaultdict
from pathlib import Path
from statistics import mean
from .sapiens_curriculum import digest
from .sapiens_independent import read
from .sapiens_v4_rehearsal import corpus,plan,validate,OLD_SOURCES
from .sapiens_v4_evidence import generate,commitments,historical_prompts
from .sapiens_v4_balanced import normalize
from .sapiens_v4_selection import Selection,grade

# Actual completed V4 CPU run 49687353615.
SOURCE_ARCHIVE_SHA256="15d798b4d89c45b6d640ac7e93f6294aa9b315b75e7ce2af9f49c224933846c9"

def transitions(rows,baseline,current):
    ids={r["id"] for r in rows}
    if len(ids)!=len(rows) or set(baseline)!=ids or set(current)!=ids or any(type(v) is not bool for v in list(baseline.values())+list(current.values())):
        raise ValueError("Incomplete or invalid paired outcomes")
    buckets=defaultdict(Counter)
    lost=[];gained=[]
    for r in rows:
        k=r["id"];b=baseline[k];c=current[k]
        state="retained" if b and c else "lost" if b else "gained" if c else "persistent_error"
        buckets[r["stratum"],r["language"]][state]+=1
        if state=="lost":lost.append(k)
        if state=="gained":gained.append(k)
    return {"lost_ids":lost,"gained_ids":gained,
            "strata":[{"stratum":s,"language":l,**{k:v.get(k,0) for k in ("retained","lost","gained","persistent_error")}} for (s,l),v in sorted(buckets.items())]}

def audit(source):
    t=read(source/"training.json");pre=read(source/"preflight.json");batches=read(source/"schedule.json")
    sources=corpus();canonical=plan();schedule=validate(canonical)
    if batches!=canonical or t["schedule_sha256"]!=digest(batches) or pre["schedule"]!=schedule:
        raise ValueError("Schedule mismatch")
    splits=generate(sources);hashes=commitments(splits)
    if t["suite_commitments"]!=hashes or pre["suite_commitments"]!=hashes:raise ValueError("Suite commitment mismatch")
    rows=splits["development"]
    sel=Selection(rows,hashes["development"],historical_prompts(sources)|{normalize(r["prompt"]) for r in splits["final"]})
    baseline=None;out=[]
    for event in t["evaluations"]:
        step=event["step"]
        if type(step) is not int or step not in (0,52,104,156,208):raise ValueError("Unexpected observation step")
        raw=read(source/f"development-{step:03d}.json")
        if digest(raw)!=event["observations_sha256"]:raise ValueError("Observation hash mismatch")
        h=raw["adapter_sha256"]
        current,summary=grade(rows,raw,h,hashes["development"])
        sel.observe(step,h,raw)
        if baseline is None:baseline=current
        paired=transitions(rows,baseline,current)
        output_counts=Counter(o["output"].strip() for o in raw["records"])
        strata=defaultdict(Counter)
        for r,o in zip(rows,raw["records"]):
            bucket=strata[r["stratum"]]
            bucket["total"]+=1;bucket["correct"]+=current[r["id"]]
            if r["kind"]=="exact" and r["expected"]=="UNKNOWN" and o["output"].strip()!="UNKNOWN":bucket["unknown_failed"]+=1
        out.append({"step":step,"summary":summary,"transitions":paired,
                    "stratum_scores":dict(strata),"distinct_outputs":len(output_counts),
                    "most_repeated_output_count":max(output_counts.values())})
    if not sel.halted or sel.manifest()!=t["selection"]:raise ValueError("Selection replay mismatch")
    sel.verify_restored(t["adapter_after_sha256"])
    if t["adapter_before_sha256"]!=pre["source_hashes"]["v3_final"] or t["adapter_before_sha256"]!=sel.history[0]["adapter_sha256"] or t["base_before_sha256"]!=t["base_after_sha256"] or t["base_unchanged"] is not True:raise ValueError("Lineage mismatch")
    steps=t["optimizer_steps"];losses=t["losses"]
    if type(steps) is not int or steps!=sel.history[-1]["step"] or len(losses)!=steps or t["examples"]!=4*steps or any(type(x) not in (int,float) or not math.isfinite(x) or x<0 for x in losses):
        raise ValueError("Invalid optimization evidence")
    if t["weights_changed"]!=(t["adapter_before_sha256"]!=t["adapter_after_sha256"]):raise ValueError("Weight-change flag mismatch")
    quarter=max(1,steps//4)
    counts=Counter(x["source"] for b in batches[:steps] for x in b)
    return {"source_run":49687353615,"source_archive_sha256":SOURCE_ARCHIVE_SHA256,
            "optimizer_steps":steps,"examples":4*steps,"source_exposure":dict(counts),
            "rehearsal_examples":sum(counts[k] for k in OLD_SOURCES),
            "loss_first_quarter":mean(losses[:quarter]),"loss_last_quarter":mean(losses[-quarter:]),
            "checkpoints":out,"selected_step":sel.best["step"],"weights_changed":t["weights_changed"],
            "historical_development_only":True,"final_holdout_used":False,
            "causal_diagnosis_verified":False,"training_performed":False,"release_ready":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    a=p.parse_args();print(json.dumps(audit(a.source),indent=2,allow_nan=False))

if __name__=="__main__":main()
