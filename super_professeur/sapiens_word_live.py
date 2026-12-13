"""Evaluate grounded arithmetic candidates on the same pinned GSM8K sample."""
import argparse
import asyncio
import json
import random
import urllib.request
from collections import Counter
from pathlib import Path
from .sapiens_gsm8k import URL,SHA256,MODEL,REVISION,load,extract
from .sapiens_cpu import CPUModel
from .sapiens_word_neural import word_candidates

async def evaluate(model,rows,count=12,seed=20261217):
    if not 1<=count<=32 or len(rows)<count:raise ValueError("Invalid sample count")
    records=[]
    for index in sorted(random.Random(seed).sample(range(len(rows)),count)):
        item=rows[index];expected=extract("#### "+item["answer"].rsplit("####",1)[1].strip())
        if expected is None:raise ValueError("Invalid reference answer")
        r=await word_candidates([model],item["question"])
        candidates=r["candidates"];actual=extract(candidates[0]["answer"]) if candidates else None
        records.append({"index":index,"expected":str(expected),"actual":str(actual) if actual is not None else None,
                        "passed":actual==expected,"candidate_available":bool(candidates),
                        "status":r["status"],"trials":r["trials"],"model_calls":r["model_calls"]})
    return {"dataset":"GSM8K test","dataset_sha256":SHA256,"source":URL,"seed":seed,"sample_size":count,
            "passed":sum(r["passed"] for r in records),"candidate_count":sum(r["candidate_available"] for r in records),
            "model_calls":sum(r["model_calls"] for r in records),
            "failure_categories":dict(Counter(t["status"] for r in records for t in r["trials"])),
            "attempt_categories":dict(Counter(a["status"] for r in records for t in r["trials"] for a in t.get("attempts",[]))),
            "quality_gate_passed":False,
            "provider_errors":sum(t["status"]=="provider_unavailable" for r in records for t in r["trials"]),
            "records":records,"training_contamination_ruled_out":False,
            "scope":"same public sample as direct baseline; no semantic correctness certification"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--allow-download",action="store_true")
    p.add_argument("--dataset",type=Path)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    if args.dataset:
        if args.dataset.stat().st_size>1_000_000:p.error("Dataset too large")
        raw=args.dataset.read_bytes()
    elif args.allow_download:
        with urllib.request.urlopen(URL,timeout=30) as r:raw=r.read(1_000_001)
    else:p.error("Explicit download permission or cached dataset required")
    rows=load(raw);model=CPUModel(MODEL,REVISION,args.allow_download)
    r=asyncio.run(evaluate(model,rows))
    r.update(model=MODEL,revision=REVISION)
    args.output.write_text(json.dumps(r,indent=2),encoding="utf-8")
    print(json.dumps(r,indent=2))
    # This exit status means the diagnostic ran, not that quality passed.
    return 0 if r["provider_errors"]==0 and r["model_calls"]>0 else 1

if __name__=="__main__":raise SystemExit(main())
