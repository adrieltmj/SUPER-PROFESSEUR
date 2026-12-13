"""Actual model diagnosis using the checkpoint author's recommended chat format.

The same 12 development questions are used; changed prompt and budget are a
combined intervention, not an isolated causal experiment or an independent exam.
"""
import argparse
import asyncio
from collections import Counter
from fractions import Fraction
import json
import random
import re
import urllib.request
from pathlib import Path
from .sapiens_cpu import CPUModel
from .sapiens_gsm8k import URL,SHA256,load,extract,parse_number
from .sapiens_specialist_live import MODEL,REVISION
from .providers import ProviderError

SYSTEM=r"Please reason step by step, and put your final answer within \boxed{}."
SEED=20261217
COUNT=12
BUDGET=1024

def final_number(text):
    """Accept exactly one terminal explicit answer, including common LaTeX wrappers.

    No last-number heuristic, no rounding, no selecting the answer closest to the reference.
    """
    if not isinstance(text,str) or len(text)>20000:return None
    if text.count(r"\boxed")==0:return extract(text)
    if text.count(r"\boxed")!=1:return None
    # Strip only matching presentation wrappers directly surrounding the box.
    match=re.search(r"(?P<open>\\\[|\\\(|\$\$|\$)?\\boxed\{(?P<num>\\(?:dfrac|frac)\{[+-]?\d{1,30}\}\{\d{1,30}\}|[^{}]+)\}(?P<close>\\\]|\\\)|\$\$|\$)?[ \t]*\.?\s*$",text)
    if not match:return None
    pairs={None:None,r"\[":r"\]",r"\(":r"\)","$":"$","$$":"$$"}
    if pairs[match["open"]]!=match["close"]:return None
    num=match["num"].strip()
    fraction=re.fullmatch(r"\\(?:dfrac|frac)\{([+-]?\d{1,30})\}\{(\d{1,30})\}",num)
    if fraction:
        try:return Fraction(int(fraction[1]),int(fraction[2]))
        except ZeroDivisionError:return None
    return parse_number(num)

def classify(response,expected):
    text=response["text"]
    actual=final_number(text)
    if actual is not None:
        return ("correct" if actual==expected else "wrong_answer"),actual
    if not text.strip():return "empty_output",None
    if response["stop_reason"]=="token_limit":return "unparsed_at_token_limit",None
    return "unparsed_before_token_limit",None

async def evaluate(model,rows,count=COUNT,seed=SEED,budget=BUDGET,indices=None):
    if type(count) is not int or not 1<=count<=32 or len(rows)<count:
        raise ValueError("Invalid sample count")
    if indices is None:indices=sorted(random.Random(seed).sample(range(len(rows)),count))
    if len(indices)!=count or any(type(i) is not int or not 0<=i<len(rows) for i in indices) or len(set(indices))!=count:
        raise ValueError('Invalid evaluation indices')
    records=[]
    for index in sorted(indices):
        item=rows[index]
        expected=extract("#### "+item["answer"].rsplit("####",1)[1].strip())
        if expected is None:raise ValueError("Invalid reference answer")
        try:
            response=await model.generate_profile(item["question"],SYSTEM,budget)
            status,actual=classify(response,expected)
            record={"index":index,"expected":str(expected),"actual":str(actual) if actual is not None else None,
                    "status":status,"inference_completed":True,"generation":response}
        except ProviderError:
            record={"index":index,"expected":str(expected),"actual":None,
                    "status":"provider_unavailable","inference_completed":False}
        records.append(record)
    correct=sum(r["status"]=="correct" for r in records)
    completed=sum(r["inference_completed"] for r in records)
    return {"dataset":"GSM8K test","source":URL,"dataset_sha256":SHA256,"seed":seed,
            "sample_size":count,"budget":budget,"system_prompt":SYSTEM,
            "correct":correct,"inference_completed":completed,
            "categories":dict(Counter(r["status"] for r in records)),
            "records":records,"development_sample_reused":True,
            "training_contamination_ruled_out":False,
            "threshold_for_next_experiment":6,
            "development_threshold_passed":count==COUNT and correct>=6 and completed==COUNT,
            "independent_quality_gate_passed":False,"semantic_certification":False}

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
    model=CPUModel(MODEL,REVISION,args.allow_download)
    report=asyncio.run(evaluate(model,load(raw)))
    report.update(model=MODEL,revision=REVISION)
    args.output.write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k!="records"},indent=2))
    return 0 if report["development_threshold_passed"] else 1

if __name__=="__main__":raise SystemExit(main())
