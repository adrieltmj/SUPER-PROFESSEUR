"""Compare specialist direct and indexed arithmetic on a fixed public sample."""
import argparse
import asyncio
import json
import random
import re
import urllib.request
from pathlib import Path
from collections import Counter
from .contracts import ModelRequest
from .providers import ProviderError
from .sapiens_cpu import CPUModel
from .sapiens_gsm8k import URL,SHA256,load,extract,parse_number
from .sapiens_indexed import propose

MODEL="Qwen/Qwen2.5-Math-1.5B-Instruct"
REVISION="f903dd76e2a9741d582f2a31248f1f5d0ac0e2bf"

def extract_specialist(text):
    result=extract(text)
    if result is not None:return result
    # One explicit terminal boxed numeric answer only; reject multiple boxes.
    if not isinstance(text,str) or len(text)>20000 or text.count(r"\boxed")!=1:return None
    match=re.search(r"\\boxed\{([^{}]+)\}\s*\.?\s*$",text.strip())
    return parse_number(match[1]) if match else None

async def evaluate(model,rows,count=12,seed=20261217,excluded=()):
    pool=[i for i in range(len(rows)) if i not in set(excluded)]
    if not 1<=count<=32 or len(pool)<count:raise ValueError("Invalid sample")
    records=[]
    for i in sorted(random.Random(seed).sample(pool,count)):
        item=rows[i];question=item["question"];expected=extract("#### "+item["answer"].rsplit("####",1)[1].strip())
        if expected is None:raise ValueError("Invalid reference answer")
        try:
            response=await model.generate(ModelRequest("Solve the math problem. Put the final numeric answer in \\boxed{NUMBER}. No units inside the box.\n"+question,384))
            direct=extract_specialist(response.text);completed=True
        except ProviderError:direct=None;completed=False
        r=await propose(model,question)
        actual=parse_number(r["answer"]) if r["status"]=="candidate" else None
        records.append({"index":i,"expected":str(expected),"direct":str(direct) if direct is not None else None,
                        "indexed":str(actual) if actual is not None else None,"direct_passed":direct==expected,
                        "indexed_passed":actual==expected,"direct_completed":completed,
                        "indexed_status":r["status"],"indexed_calls":r["model_calls"]})
    return {"dataset":"GSM8K test","source":URL,"dataset_sha256":SHA256,"seed":seed,"sample_size":count,
            "direct_passed":sum(r["direct_passed"] for r in records),"indexed_passed":sum(r["indexed_passed"] for r in records),
            "direct_completed":sum(r["direct_completed"] for r in records),"indexed_statuses":dict(Counter(r["indexed_status"] for r in records)),
            "records":records,"development_sample_reused":not bool(excluded),"excluded_indices":sorted(excluded),"training_contamination_ruled_out":False,
            "semantic_certification":False,"quality_gate_passed":False}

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
    print(json.dumps(report,indent=2))
    return 0 if report["direct_completed"]==report["sample_size"] and not report["indexed_statuses"].get("provider_unavailable") else 1

if __name__=="__main__":raise SystemExit(main())
