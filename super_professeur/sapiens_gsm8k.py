"""Pinned public external benchmark sample; no training, no hidden answer in prompts."""
import argparse
import asyncio
import hashlib
import json
import random
import re
import urllib.request
from pathlib import Path
from fractions import Fraction
from .contracts import ModelRequest
from .providers import ProviderError
from .hybrid import answer_question
from .sapiens_cpu import CPUModel

URL="https://raw.githubusercontent.com/openai/grade-school-math/3101c7d5072418e28b9008a6636bde82a006892c/grade_school_math/data/test.jsonl"
SHA256="3730d312f6e3440559ace48831e51066acaca737f6eabec99bccb9e4b3c39d14"
MODEL="Qwen/Qwen2.5-1.5B-Instruct"
REVISION="989aa7980e4cf806f80c7fef2b1adb7bc71aa306"
NUMBER=r"[+-]?(?:[0-9]{1,30}(?:\.[0-9]{1,12})?|[0-9]{1,30}/[0-9]{1,30})"
def parse_number(text):
    text=text.strip()
    if "," in text and not re.fullmatch(r"[+-]?[0-9]{1,3}(?:,[0-9]{3})+(?:\\.[0-9]{1,12})?",text):return None
    text=text.replace(",","")
    if not re.fullmatch(NUMBER,text):return None
    try:return Fraction(text)
    except (ValueError,ZeroDivisionError):return None

def extract(text):
    if not isinstance(text,str) or len(text)>20000:return None
    # Strict single number or explicit final-answer marker on the last nonempty line.
    direct=parse_number(text)
    if direct is not None:return direct
    last=text.strip().splitlines()[-1] if text.strip() else ""
    match=re.fullmatch(r"(?:####\s*|(?:final answer|answer):\s*)(.+)",last.strip(),re.I)
    return parse_number(match[1]) if match else None

def load(raw):
    if len(raw)>1_000_000 or hashlib.sha256(raw).hexdigest()!=SHA256:
        raise ValueError("External dataset checksum mismatch")
    rows=[json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    if len(rows)!=1319:raise ValueError("Unexpected GSM8K split size")
    return rows

async def evaluate(model,rows,count=12,seed=20261217):
    if not 1<=count<=32 or len(rows)<count:raise ValueError("Sample exceeds bounds")
    indexes=sorted(random.Random(seed).sample(range(len(rows)),count));records=[]
    for i in indexes:
        item=rows[i];question=item["question"]
        expected=extract("#### "+item["answer"].rsplit("####",1)[1].strip())
        if expected is None:raise ValueError("Invalid reference answer")
        # Never supply reference solution to the model.
        baseline=answer_question(question,None)
        base_value=extract(baseline["answer"]) if isinstance(baseline["answer"],str) else None
        try:
            response=await model.generate(ModelRequest("Solve this math word problem. You may show a short calculation. End with a separate line 'Final answer: NUMBER' with no units.\n"+question,192))
            actual=extract(response.text);completed=True
        except ProviderError:
            actual=None;completed=False
        records.append({"index":i,"expected":str(expected),"actual":str(actual) if actual is not None else None,
                        "passed":actual==expected,"inference_completed":completed,
                        "baseline_status":baseline["status"],"baseline_passed":base_value==expected})
    return {"dataset":"GSM8K test","source":URL,"dataset_sha256":SHA256,"seed":seed,
            "sample_size":count,"passed":sum(x["passed"] for x in records),
            "inference_completed":sum(x["inference_completed"] for x in records),
            "baseline_passed":sum(x["baseline_passed"] for x in records),"records":records,
            "external_authored":True,"training_contamination_ruled_out":False,
            "scope":"small public benchmark sample; not a human-learning or general-intelligence evaluation"}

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
    else:p.error("Explicit download permission or local dataset required")
    rows=load(raw)
    model=CPUModel(MODEL,REVISION,args.allow_download)
    report=asyncio.run(evaluate(model,rows))
    report.update(model=MODEL,revision=REVISION)
    args.output.write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report,indent=2))
    return 0 if report["inference_completed"]==report["sample_size"] else 1

if __name__=="__main__":raise SystemExit(main())
