"""Experimental numeric-box scoring, isolated from frozen acceptance gates."""
import re
import argparse
import json
import urllib.request
from pathlib import Path
from collections import Counter
from .sapiens_neural_profile import final_number,classify
from .sapiens_profile_holdout import acceptance
from .sapiens_gsm8k import URL,load,extract

def boxed_number(text):
    """One explicit numeric box in the final paragraph, with conservative suffix rules.

    Measures the declared numeric answer, not the truth of surrounding prose.
    The historic grader remains unchanged.
    """
    old=final_number(text)
    if old is not None:return old
    if not isinstance(text,str) or len(text)>20000 or text.count(r"\boxed")!=1:return None
    last=re.split(r"\n\s*\n",text.strip())[-1]
    m=re.search(r"(?P<open>\\\[|\\\(|\$\$|\$)?\s*\\boxed\{(?P<num>\\(?:dfrac|frac)\{[+-]?\d{1,30}\}\{\d{1,30}\}|[^{}]+)\}\s*(?P<close>\\\]|\\\)|\$\$|\$)?(?P<suffix>.*)$",last,re.S)
    if not m:return None
    pairs={None:None,r"\[":r"\]",r"\(":r"\)","$":"$","$$":"$$"}
    if pairs[m["open"]]!=m["close"]:return None
    suffix=m["suffix"].strip()
    # Only one short descriptive suffix. Reject alternatives, negations,
    # additional quantities, operators, commands and sentence chains.
    if suffix and suffix!=".":
        if not re.fullmatch(r"[A-Za-z]+(?:[ '-][A-Za-z]+){0,15}\.?",suffix):return None
        if re.search(r"\b(?:not|wrong|incorrect|false|but|or|instead|however|except|maybe|rather|unless|never|alternative|uncertain)\b",suffix,re.I):return None
    # Reuse the existing exact numeric parser; do not infer from reference.
    return final_number(r"\boxed{"+m["num"]+"}")

def regrade(report,rows):
    old=acceptance(report,rows)
    if not old["checks"]["exact_disjoint_split_and_profile"] or not old["checks"]["raw_outputs_and_reference_scores_consistent"]:
        raise ValueError("Invalid historical report")
    records=[]
    for r in report["records"]:
        expected=extract("#### "+rows[r["index"]]["answer"].rsplit("####",1)[1].strip())
        actual=boxed_number(r.get("generation",{}).get("text",""))
        records.append({"index":r["index"],"historical_status":r["status"],
                        "experimental_status":"unparsed" if actual is None else "correct" if actual==expected else "wrong_answer",
                        "experimental_answer":str(actual) if actual is not None else None})
    return {"official_correct":old["correct"],"experimental_correct":sum(r["experimental_status"]=="correct" for r in records),
            "experimental_categories":dict(Counter(r["experimental_status"] for r in records)),
            "total":old["total"],"records":records,"official_gate_passed":old["direct_diagnostic_passed"],
            "official_score_changed":False,"new_inference_calls":0,"intelligence_gain_isolated":False}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("report",type=Path)
    p.add_argument("--allow-download",action="store_true")
    args=p.parse_args()
    if not args.allow_download:p.error("Explicit download permission required")
    if args.report.stat().st_size>1_000_000:p.error("Report too large")
    with urllib.request.urlopen(URL,timeout=30) as r:rows=load(r.read(1_000_001))
    print(json.dumps(regrade(json.loads(args.report.read_text(encoding="utf-8")),rows),indent=2))
    return 0

if __name__=="__main__":raise SystemExit(main())
