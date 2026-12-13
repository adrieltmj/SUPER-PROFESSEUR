"""Public development diagnostic: candidate coverage and selection are distinct metrics."""
import argparse
import asyncio
import json
import random
import urllib.request
from pathlib import Path
from collections import Counter
from .sapiens_choices import options,propose
from .sapiens_indexed import inspect
from .sapiens_gsm8k import URL,SHA256,load,extract,parse_number,MODEL,REVISION
from .sapiens_cpu import CPUModel

async def evaluate(model,rows,count=12,seed=20261217):
    if not 1<=count<=32 or len(rows)<count:raise ValueError("Invalid sample")
    records=[]
    for index in sorted(random.Random(seed).sample(range(len(rows)),count)):
        item=rows[index];question=item["question"]
        expected=extract("#### "+item["answer"].rsplit("####",1)[1].strip())
        if expected is None:raise ValueError("Invalid reference answer")
        # Coverage is measured offline, never supplied to the selecting model.
        candidates=options(question)
        covered=any(parse_number(inspect(c["expression"],question)["answer"])==expected for c in candidates)
        result=await propose(model,question)
        actual=parse_number(result["answer"]) if result["status"]=="candidate" else None
        records.append({"index":index,"expected":str(expected),"actual":str(actual) if actual is not None else None,
                        "covered_by_numeric_answer":covered,"candidate_count":len(candidates),
                        "passed":actual==expected,"status":result["status"],"model_calls":result["model_calls"]})
    return {"dataset":"GSM8K test","dataset_sha256":SHA256,"seed":seed,"sample_size":count,
            "correct":sum(r["passed"] for r in records),
            "numeric_coverage":sum(r["covered_by_numeric_answer"] for r in records),
            "selected":sum(r["status"]=="candidate" for r in records),
            "model_calls":sum(r["model_calls"] for r in records),
            "statuses":dict(Counter(r["status"] for r in records)),"records":records,
            "development_sample_reused":True,"semantic_certification":False,
            "training_contamination_ruled_out":False,"quality_gate_passed":False}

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
    else:p.error("Explicit download permission required")
    result=asyncio.run(evaluate(CPUModel(MODEL,REVISION,args.allow_download),load(raw)))
    result.update(model=MODEL,revision=REVISION)
    args.output.write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps(result,indent=2))
    return 0 if not result["statuses"].get("provider_unavailable") else 1

if __name__=="__main__":raise SystemExit(main())
