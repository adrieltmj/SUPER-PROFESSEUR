"""Regrade immutable V0.16 public outputs with both historical graders."""
import argparse
import json
from collections import Counter
from pathlib import Path
from .sapiens_neural_profile import classify,SEED,COUNT,BUDGET,SYSTEM
from .sapiens_specialist_live import MODEL,REVISION,extract_specialist
from .sapiens_gsm8k import SHA256,extract
from .sapiens_holdout import development_indices

def audit(report,rows):
    if (report["dataset_sha256"]!=SHA256 or report["seed"]!=SEED or report["sample_size"]!=COUNT
        or report["budget"]!=BUDGET or report["system_prompt"]!=SYSTEM
        or report["model"]!=MODEL or report["revision"]!=REVISION
        or sorted(r["index"] for r in report["records"])!=development_indices(len(rows))):
        raise ValueError("Unexpected historical experiment")
    records=[]
    for r in report["records"]:
        expected=extract("#### "+rows[r["index"]]["answer"].rsplit("####",1)[1].strip())
        if expected is None or r["expected"]!=str(expected):raise ValueError("Reference mismatch")
        if r["inference_completed"] is not True:raise ValueError("Historical call not complete")
        g=r["generation"]
        if g["provider"]!=MODEL+"@"+REVISION or g["budget"]!=BUDGET:
            raise ValueError("Historical profile mismatch")
        status,actual=classify(g,expected)
        if r["status"]!=status or r["actual"]!=(str(actual) if actual is not None else None):
            raise ValueError("Historical score mismatch")
        old=extract_specialist(g["text"])
        records.append({"index":r["index"],"status":status,"old_grader_correct":old==expected,
                        "new_grader_correct":status=="correct","stop_reason":g["stop_reason"],
                        "generated_tokens":g["generated_tokens"],
                        "box_count":g["text"].count(r"\boxed")})
    if sum(r["new_grader_correct"] for r in records)!=report["correct"]:
        raise ValueError("Aggregate mismatch")
    return {"same_outputs":True,"old_grader_correct":sum(r["old_grader_correct"] for r in records),
            "new_grader_correct":sum(r["new_grader_correct"] for r in records),
            "stop_reasons":dict(Counter(r["stop_reason"] for r in records)),
            "unparsed_box_counts":[r["box_count"] for r in records if r["status"].startswith("unparsed")],
            "records":records,"new_inference_calls":0,"causal_model_gain_isolated":False}

def main():
    import urllib.request
    from .sapiens_gsm8k import URL,load
    p=argparse.ArgumentParser()
    p.add_argument("report",type=Path)
    p.add_argument("--allow-download",action="store_true")
    args=p.parse_args()
    if not args.allow_download:p.error("Explicit public dataset download permission required")
    if args.report.stat().st_size>1_000_000:p.error("Report too large")
    with urllib.request.urlopen(URL,timeout=30) as r:rows=load(r.read(1_000_001))
    result=audit(json.loads(args.report.read_text(encoding="utf-8")),rows)
    print(json.dumps(result,indent=2))
    return 0

if __name__=="__main__":raise SystemExit(main())
