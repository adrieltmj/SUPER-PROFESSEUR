"""Read-only diagnosis of the frozen V0.17 public holdout report."""
import argparse
import json
import urllib.request
from collections import Counter
from pathlib import Path
from .sapiens_profile_holdout import acceptance
from .sapiens_gsm8k import URL,load

def diagnose(report,rows):
    gate=acceptance(report,rows)
    if not gate["checks"]["exact_disjoint_split_and_profile"] or not gate["checks"]["raw_outputs_and_reference_scores_consistent"]:
        raise ValueError("Untrusted report")
    cases=[]
    for r in report["records"]:
        if r["status"]=="correct":continue
        g=r.get("generation",{})
        raw=g.get("text","")
        boxes=raw.count(r"\boxed")
        cases.append({"index":r["index"],"status":r["status"],"stop_reason":g.get("stop_reason"),
                      "box_count":boxes,"generated_tokens":g.get("generated_tokens"),
                      "terminal_output":raw[-600:],"category":(
                          "multiple_boxes" if boxes>1 else "single_box_unrecognized" if boxes==1
                          else "no_box" if raw else "empty_or_unavailable")})
    return {"official_correct":gate["correct"],"total":gate["total"],
            "official_gate_passed":gate["direct_diagnostic_passed"],
            "categories":dict(Counter(r["category"] for r in cases if r["status"].startswith("unparsed"))),
            "cases":cases,"new_inference_calls":0,"official_score_changed":False}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("report",type=Path)
    p.add_argument("--allow-download",action="store_true")
    args=p.parse_args()
    if not args.allow_download:p.error("Explicit public dataset download permission required")
    if args.report.stat().st_size>1_000_000:p.error("Report too large")
    with urllib.request.urlopen(URL,timeout=30) as r:rows=load(r.read(1_000_001))
    result=diagnose(json.loads(args.report.read_text(encoding="utf-8")),rows)
    print(json.dumps(result,indent=2))
    return 0

if __name__=="__main__":raise SystemExit(main())
