"""Predeclared disjoint public evaluation; not an independently supervised examination."""
import argparse
import asyncio
import json
import random
import urllib.request
from pathlib import Path
from .sapiens_specialist_live import MODEL,REVISION,evaluate
from .sapiens_gsm8k import URL,SHA256,load,parse_number
from .sapiens_cpu import CPUModel

DEVELOPMENT_SEED=20261217
HOLDOUT_SEED=20261219
COUNT=24

def development_indices(size):
    if size<12:raise ValueError("Dataset too small")
    return sorted(random.Random(DEVELOPMENT_SEED).sample(range(size),12))

def holdout_indices(size):
    excluded=set(development_indices(size))
    pool=[i for i in range(size) if i not in excluded]
    if len(pool)<COUNT:raise ValueError("Dataset too small")
    return sorted(random.Random(HOLDOUT_SEED).sample(pool,COUNT))

def acceptance(report,size=1319):
    """Provisional engineering targets, not an estimate of universal intelligence."""
    n=report["sample_size"]
    rows=report["records"]
    indices=[r["index"] for r in rows]
    valid_sample=(n==COUNT and len(rows)==n
                  and all(type(i) is int for i in indices)
                  and sorted(indices)==holdout_indices(size)
                  and report["excluded_indices"]==development_indices(size)
                  and report["seed"]==HOLDOUT_SEED
                  and report.get("dataset_sha256")==SHA256)
    def correct(r,field):
        expected=r.get("expected")
        actual=r.get(field)
        if not isinstance(expected,str) or not isinstance(actual,str):return False
        target=parse_number(expected)
        return target is not None and parse_number(actual)==target
    direct=sum(r["direct_completed"] is True and correct(r,"direct") for r in rows)
    indexed=sum(r["indexed_status"]=="candidate" and correct(r,"indexed") for r in rows)
    consistent_flags=all(r["direct_passed"] is (r["direct_completed"] is True and correct(r,"direct"))
                         and r["indexed_passed"] is (r["indexed_status"]=="candidate" and correct(r,"indexed"))
                         for r in rows)
    coverage=sum(r["indexed_status"]=="candidate" for r in rows)
    checks={"disjoint_24_cases":valid_sample,
            "score_flags_consistent":consistent_flags,
            "direct_all_completed":sum(r["direct_completed"] is True for r in rows)==COUNT,
            "indexed_no_provider_error":all(r["indexed_status"]!="provider_unavailable" for r in rows),
            "direct_at_least_18":direct>=18,
            "indexed_at_least_18":indexed>=18,
            "indexed_at_least_20_candidates":coverage>=20}
    return {"checks":checks,"provisional_quality_gate_passed":all(checks.values()),
            "direct_correct":direct,"indexed_correct":indexed,"indexed_coverage":coverage,
            "scope":"24-case public disjoint sample; preliminary engineering threshold only",
            "independent_review":False,"general_intelligence_certified":False}

async def run(model,rows):
    excluded=development_indices(len(rows))
    r=await evaluate(model,rows,COUNT,HOLDOUT_SEED,excluded=excluded)
    r["acceptance"]=acceptance(r,len(rows))
    return r

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-download",action="store_true")
    parser.add_argument("--dataset",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    if args.dataset:
        if args.dataset.stat().st_size>1_000_000:parser.error("Dataset too large")
        raw=args.dataset.read_bytes()
    elif args.allow_download:
        with urllib.request.urlopen(URL,timeout=30) as response:raw=response.read(1_000_001)
    else:parser.error("Explicit download permission required")
    rows=load(raw)
    model=CPUModel(MODEL,REVISION,args.allow_download)
    result=asyncio.run(run(model,rows))
    result.update(model=MODEL,revision=REVISION)
    args.output.write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps(result["acceptance"],indent=2))
    # Real quality gate, not a transport success check.
    return 0 if result["acceptance"]["provisional_quality_gate_passed"] else 1

if __name__=="__main__":raise SystemExit(main())
