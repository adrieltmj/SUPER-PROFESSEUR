"""Explicitly authorized CPU experiment on the expanded synthetic curriculum."""
import argparse
import asyncio
import json
from pathlib import Path

from .sapiens_curriculum import generate as original
from .sapiens_curriculum_v2 import generate, validate
from .sapiens_training import MODEL, REVISION, RANK, ALPHA, evaluate, train, audit_report


def compare(before, after, splits):
    checks = {}
    for name in ("validation", "transfer", "retention"):
        rows = splits[name]
        b,a = before[name],after[name]
        valid = audit_report(b,rows) and audit_report(a,rows)
        checks[name+"_integrity"] = valid
        checks[name+"_complete"] = valid and b["completed"] == a["completed"] == len(rows)
        checks[name+"_no_regression"] = valid and all(
            not x["correct"] or y["correct"] for x,y in zip(b["records"],a["records"]))
        if name != "retention":
            checks[name+"_threshold"] = valid and a["correct"]*4 >= len(rows)*3
            checks[name+"_gain"] = valid and a["correct"] > b["correct"]
    return {"checks":checks,"pilot_quality_passed":all(checks.values()),
            "independent_qualification":False,"automatic_promotion":False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--execute",action="store_true")
    p.add_argument("--allow-download",action="store_true")
    p.add_argument("--output",type=Path,required=True)
    args = p.parse_args()
    if not args.execute:
        p.error("Explicit experiment authorization required")
    if args.output.exists():
        p.error("Choose a new output directory to preserve prior experiments")
    splits = generate()
    manifest = validate(splits)
    evaluation = {k:splits[k] for k in ("validation","transfer")}
    # Exposed historical validation is a regression diagnostic only.
    evaluation["retention"] = original()["validation"]
    from .sapiens_cpu import CPUModel
    from safetensors.torch import save_file
    cpu = CPUModel(MODEL,REVISION,allow_download=args.allow_download)
    before = {k:asyncio.run(evaluate(cpu,rows)) for k,rows in evaluation.items()}
    adapters,training = train(cpu,splits["train"])
    after = {k:asyncio.run(evaluate(cpu,rows)) for k,rows in evaluation.items()}
    quality = compare(before,after,evaluation)
    args.output.mkdir(parents=True,exist_ok=False)
    save_file({k:v.detach().cpu().contiguous() for k,v in adapters.items()},
              str(args.output/"experimental_adapter.safetensors"),
              metadata={"model":MODEL,"revision":REVISION,"rank":str(RANK),"alpha":str(ALPHA)})
    report = {"model":MODEL,"revision":REVISION,"corpus":manifest,
              "training":training,"before":before,"after":after,"quality":quality,
              "training_performed":True,"historical_holdout_trained":False}
    (args.output/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(quality,indent=2))
    return 0 if quality["pilot_quality_passed"] else 1


if __name__=="__main__":
    raise SystemExit(main())
