"""Fail-closed staged validation. No self-modification, no automatic release."""
import argparse
import asyncio
import json
import urllib.request
from pathlib import Path
from collections import Counter
from .sapiens_profile_holdout import acceptance
from .sapiens_holdout import COUNT,holdout_indices
from .sapiens_gsm8k import URL,load,extract,parse_number
from .sapiens_specialist_live import MODEL,REVISION
from .sapiens_indexed import propose

def decision(report,rows,conclusion):
    direct=acceptance(report,rows)
    advance=conclusion=="success" and direct["direct_diagnostic_passed"]
    return {"stage":"direct_review","upstream_conclusion":conclusion,"direct":direct,
            "advance":advance,"next_stage":"indexed_evaluation" if advance else "diagnose_direct_failure",
            "automatic_release":False,"sapiens_complete":False}

async def indexed_stage(report,rows,conclusion,model_factory):
    review=decision(report,rows,conclusion)
    if not review["advance"]:
        return {**review,"status":"blocked","model_calls":0}
    # Do not download model weights or perform inference before the gate passes.
    model=model_factory()
    records=[]
    for index in holdout_indices(len(rows)):
        item=rows[index]
        expected=extract("#### "+item["answer"].rsplit("####",1)[1].strip())
        if expected is None:raise ValueError("Invalid reference")
        r=await propose(model,item["question"])
        actual=parse_number(r["answer"]) if r["status"]=="candidate" else None
        records.append({"index":index,"expected":str(expected),
                        "actual":str(actual) if actual is not None else None,
                        "status":r["status"],"model_calls":r["model_calls"],
                        "correct":actual==expected,"proposal":r})
    correct=sum(r["correct"] for r in records)
    coverage=sum(r["status"]=="candidate" for r in records)
    checks={"direct_gate_passed":review["advance"],"indexed_at_least_18":correct>=18,
            "indexed_at_least_20_candidates":coverage>=20,
            "indexed_no_provider_error":all(r["status"]!="provider_unavailable" for r in records),
            "exact_sample":len(records)==COUNT}
    passed=all(checks.values())
    return {"stage":"indexed_review","status":"thresholds_met" if passed else "thresholds_not_met",
            "checks":checks,"direct":review["direct"],"indexed_correct":correct,
            "indexed_coverage":coverage,"total":COUNT,"model_calls":sum(r["model_calls"] for r in records),
            "categories":dict(Counter(r["status"] for r in records)),"records":records,
            "combined_profile_thresholds_met":passed,
            "next_stage":"independent_review" if passed else "diagnose_indexed_failure",
            "independent_review":False,"automatic_release":False,"sapiens_complete":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--report",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--phase",choices=("gate","indexed"),required=True)
    p.add_argument("--upstream-conclusion",required=True)
    p.add_argument("--allow-download",action="store_true")
    p.add_argument("--dataset",type=Path)
    args=p.parse_args()
    if args.report.stat().st_size>1_000_000:p.error("Report too large")
    report=json.loads(args.report.read_text(encoding="utf-8"))
    if args.dataset:
        if args.dataset.stat().st_size>1_000_000:p.error("Dataset too large")
        raw=args.dataset.read_bytes()
    elif args.allow_download:
        with urllib.request.urlopen(URL,timeout=30) as response:raw=response.read(1_000_001)
    else:p.error("Explicit download permission required")
    rows=load(raw)
    if args.phase=="gate":
        result=decision(report,rows,args.upstream_conclusion)
        passed=result["advance"]
    else:
        from .sapiens_cpu import CPUModel
        result=asyncio.run(indexed_stage(report,rows,args.upstream_conclusion,
                                        lambda:CPUModel(MODEL,REVISION,args.allow_download)))
        passed=result.get("combined_profile_thresholds_met",False)
    args.output.write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k!="records"},indent=2))
    return 0 if passed else 1

if __name__=="__main__":raise SystemExit(main())
