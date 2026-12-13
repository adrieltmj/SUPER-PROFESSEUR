"""Paired public development comparison; no holdout tuning or gate replacement."""
import argparse
import asyncio
import json
import urllib.request
from pathlib import Path
from .sapiens_profile_audit import audit
from .sapiens_neural_profile import BUDGET,final_number
from .sapiens_specialist_live import MODEL,REVISION
from .sapiens_gsm8k import URL,load,extract
from .sapiens_format_audit import boxed_number
from .providers import ProviderError

SYSTEM=r"Identify what the question asks and all relevant stated facts. Derive the relationships, calculate step by step, then check each assumption and calculation against the original question. Do not invent missing facts. Put exactly one final numeric answer within \boxed{} on its own last line."

async def compare(model,baseline,rows):
    audit(baseline,rows)
    records=[]
    for old in baseline["records"]:
        i=old["index"];item=rows[i]
        expected=extract("#### "+item["answer"].rsplit("####",1)[1].strip())
        previous=boxed_number(old["generation"]["text"])
        try:
            g=await model.generate_profile(item["question"],SYSTEM,BUDGET)
            actual=boxed_number(g["text"]);completed=True
            if g.get("provider")!=MODEL+"@"+REVISION or g.get("budget")!=BUDGET:
                raise ValueError("Unexpected paired inference profile")
        except ProviderError:
            g={};actual=None;completed=False
        records.append({"index":i,"expected":str(expected),
                        "old_answer":str(previous) if previous is not None else None,
                        "new_answer":str(actual) if actual is not None else None,
                        "old_correct":previous==expected,"new_correct":actual==expected,
                        "new_strict_correct":final_number(g.get("text",""))==expected,
                        "completed":completed,"generation":g})
    old=sum(r["old_correct"] for r in records);new=sum(r["new_correct"] for r in records)
    gains=sum(not r["old_correct"] and r["new_correct"] for r in records)
    losses=sum(r["old_correct"] and not r["new_correct"] for r in records)
    return {"sample_size":len(records),"old_same_grader":old,"new_same_grader":new,
            "new_historical_grader":sum(r["new_strict_correct"] for r in records),
            "gains":gains,"losses":losses,"completed":sum(r["completed"] for r in records),
            "development_improvement":new>old and losses==0 and all(r["completed"] for r in records),
            "records":records,"system_prompt":SYSTEM,"budget":BUDGET,
            "same_model_and_budget":True,"development_sample_reused":True,
            "independent_quality_gate_passed":False,"training_contamination_ruled_out":False}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("baseline",type=Path)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--allow-download",action="store_true")
    args=p.parse_args()
    if not args.allow_download:p.error("Explicit download permission required")
    if args.baseline.stat().st_size>1_000_000:p.error("Report too large")
    with urllib.request.urlopen(URL,timeout=30) as r:rows=load(r.read(1_000_001))
    from .sapiens_cpu import CPUModel
    baseline=json.loads(args.baseline.read_text(encoding="utf-8"))
    audit(baseline,rows)
    result=asyncio.run(compare(CPUModel(MODEL,REVISION,True),baseline,rows))
    args.output.write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k!="records"},indent=2))
    return 0 if result["development_improvement"] else 1

if __name__=="__main__":raise SystemExit(main())
