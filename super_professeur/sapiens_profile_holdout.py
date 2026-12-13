"""Direct-only disjoint diagnostic; never substitutes for the combined quality gate."""
import argparse
import asyncio
import json
import urllib.request
from pathlib import Path
from .sapiens_neural_profile import SYSTEM,BUDGET,evaluate,classify
from .sapiens_holdout import COUNT,HOLDOUT_SEED,holdout_indices,development_indices
from .sapiens_gsm8k import URL,SHA256,load,extract
from .sapiens_specialist_live import MODEL,REVISION
from .sapiens_cpu import CPUModel

def acceptance(report,rows):
    records=report["records"]
    indices=[r["index"] for r in records]
    valid=(report["sample_size"]==COUNT and len(records)==COUNT
           and all(type(i) is int for i in indices)
           and sorted(indices)==holdout_indices(len(rows))
           and report["excluded_indices"]==development_indices(len(rows))
           and report["seed"]==HOLDOUT_SEED and report["dataset_sha256"]==SHA256
           and report["budget"]==BUDGET and report["system_prompt"]==SYSTEM
           and report["model"]==MODEL and report["revision"]==REVISION)
    correct=0;completed=0;consistent=True
    if valid:
        for r in records:
            expected=extract("#### "+rows[r["index"]]["answer"].rsplit("####",1)[1].strip())
            if expected is None:raise ValueError("Invalid dataset reference")
            if r["expected"]!=str(expected):consistent=False
            if r["inference_completed"] is not True:
                if r["status"]!="provider_unavailable" or r["actual"] is not None:consistent=False
                continue
            completed+=1
            response=r["generation"]
            if response.get("provider")!=MODEL+"@"+REVISION or response.get("budget")!=BUDGET:
                consistent=False
            tokens=response.get("generated_tokens")
            if type(tokens) is not int or not 0<=tokens<=BUDGET:consistent=False
            status,actual=classify(response,expected)
            if status!=r["status"] or r["actual"]!=(str(actual) if actual is not None else None):
                consistent=False
            correct+=int(status=="correct")
    checks={"exact_disjoint_split_and_profile":valid,
            "raw_outputs_and_reference_scores_consistent":consistent and valid,
            "all_inference_completed":completed==COUNT,
            "direct_at_least_18":correct>=18}
    return {"checks":checks,"direct_diagnostic_passed":all(checks.values()),
            "correct":correct,"total":COUNT,"completed":completed,
            "combined_quality_gate_passed":False,"independent_review":False,
            "general_intelligence_certified":False}

async def run(model,rows):
    r=await evaluate(model,rows,COUNT,HOLDOUT_SEED,BUDGET,indices=holdout_indices(len(rows)))
    r.update(model=MODEL,revision=REVISION,excluded_indices=development_indices(len(rows)),
             development_sample_reused=False,development_threshold_passed=False)
    r["acceptance"]=acceptance(r,rows)
    return r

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
    rows=load(raw)
    r=asyncio.run(run(CPUModel(MODEL,REVISION,args.allow_download),rows))
    args.output.write_text(json.dumps(r,indent=2),encoding="utf-8")
    print(json.dumps(r["acceptance"],indent=2))
    print(json.dumps(r["categories"],indent=2))
    return 0 if r["acceptance"]["direct_diagnostic_passed"] else 1

if __name__=="__main__":raise SystemExit(main())
