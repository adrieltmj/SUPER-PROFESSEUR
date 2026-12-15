"""Offline comparison of V1 and V2 adapters on identical development cases.

This experiment is not independent qualification and never activates a model.
Only locally cached checkpoints and explicitly pinned adapter files are used.
"""
import argparse
import asyncio
import gc
import json
import re
from pathlib import Path

from .sapiens_curriculum import generate as original, digest
from .sapiens_curriculum_v2 import generate, validate
from .sapiens_training import MODEL, REVISION, evaluate, audit_report
from .sapiens_qualified_integration import checked_adapter, load_offline_adapter


def suites():
    fresh = generate()
    validate(fresh)
    historic = original()
    return {"fresh_validation":fresh["validation"], "fresh_transfer":fresh["transfer"],
            "historical_validation":historic["validation"], "historical_transfer":historic["transfer"]}


def paired_metrics(old, new, rows):
    if not audit_report(old,rows) or not audit_report(new,rows):
        raise ValueError("Inconsistent raw report")
    pairs = list(zip(old["records"],new["records"]))
    completed = old["completed"] == new["completed"] == len(rows)
    gains = sum(not a["correct"] and b["correct"] for a,b in pairs)
    losses = sum(a["correct"] and not b["correct"] for a,b in pairs)
    # Separate output validity from success among valid proposals.
    def metrics(report):
        n = report["candidates"]
        return {"correct":report["correct"],"valid_plans":n,
                "incorrect_valid_plans":n-report["correct"],
                "invalid_completed_outputs":report["completed"]-n,
                "exact_reference_expressions":report["exact_expressions"],
                "correct_given_valid":report["correct"]/n if n else None}
    return {"total":len(rows),"complete":completed,"gains":gains,"losses":losses,
            "v1":metrics(old),"v2":metrics(new)}


def compare_adapters(old,new,cases):
    if set(old)!=set(new) or set(old)!=set(cases):
        raise ValueError("Mismatched evaluation suites")
    groups = {k:paired_metrics(old[k],new[k],rows) for k,rows in cases.items()}
    checks = {}
    for k,g in groups.items():
        checks[k+"_complete"] = g["complete"]
        checks[k+"_no_regression"] = g["losses"]==0
        if k.startswith("fresh_"):
            checks[k+"_threshold"] = g["v2"]["correct"]*4>=g["total"]*3
            checks[k+"_gain"] = g["gains"]>g["losses"]
    return {"groups":groups,"checks":checks,"comparison_passed":all(checks.values()),
            "independent_qualification":False,"automatic_promotion":False,
            "scope":"synthetic development and historical diagnostics"}


def run_adapter(path,pin,cases):
    if not re.fullmatch(r"[0-9a-f]{64}",pin):
        raise ValueError("Expected trusted adapter SHA-256")
    data = checked_adapter(path,pin)
    provider = load_offline_adapter(data)
    try:
        return {k:asyncio.run(evaluate(provider,rows)) for k,rows in cases.items()}
    finally:
        del provider
        gc.collect()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--execute",action="store_true")
    for name in ("v1","v2"):
        p.add_argument("--"+name,type=Path,required=True)
        p.add_argument("--"+name+"-sha256",required=True)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    if not args.execute:
        p.error("Explicit experiment authorization required")
    if args.v1_sha256==args.v2_sha256:
        p.error("Distinct adapter weights required")
    if args.output.exists():
        p.error("Choose a new report path")
    cases=suites()
    # Preflight both files before inference; load models one at a time.
    for path,pin in ((args.v1,args.v1_sha256),(args.v2,args.v2_sha256)):
        if not re.fullmatch(r"[0-9a-f]{64}",pin):
            p.error("Expected SHA-256")
        checked_adapter(path,pin)
    old=run_adapter(args.v1,args.v1_sha256,cases)
    new=run_adapter(args.v2,args.v2_sha256,cases)
    report={"model":MODEL,"revision":REVISION,"v1_adapter_sha256":args.v1_sha256,
            "v2_adapter_sha256":args.v2_sha256,"suites_sha256":digest(cases),
            "v1":old,"v2":new,"comparison":compare_adapters(old,new,cases)}
    with args.output.open("x",encoding="utf-8") as stream:
        json.dump(report,stream,indent=2)
    print(json.dumps(report["comparison"],indent=2))
    return 0 if report["comparison"]["comparison_passed"] else 1


if __name__=="__main__":
    raise SystemExit(main())
