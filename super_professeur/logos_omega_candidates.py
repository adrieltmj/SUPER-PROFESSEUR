"""Bounded candidate screening; same public development prompts as OMEGA V1.

Resolve a public checkpoint once, record immutable SHA and license, no training.
No audit partition, no tool assistance and no automatic model selection.
"""
import argparse
import asyncio
import json
import re
import time
from pathlib import Path
from .logos_omega_screen import screening_cases,run_screen,summarize
from .logos_omega_foundation import digest

CANDIDATES={
    "small":"HuggingFaceTB/SmolLM2-360M-Instruct",
    "math":"Qwen/Qwen2.5-Math-1.5B-Instruct",
}
ALLOWED_LICENSES={"apache-2.0","mit"}

def resolve(candidate):
    from huggingface_hub import HfApi
    name=CANDIDATES[candidate]
    info=HfApi().model_info(name,token=False)
    revision=info.sha
    license=getattr(info.card_data,"license",None)
    if not isinstance(revision,str) or not re.fullmatch("[0-9a-f]{40}",revision):
        raise ValueError("Immutable revision required")
    if license not in ALLOWED_LICENSES:
        raise ValueError("License review required")
    return name,revision,license

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--candidate",choices=tuple(CANDIDATES),required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--confirm-evaluation",action="store_true")
    a=p.parse_args()
    if not a.confirm_evaluation or a.output.exists():
        p.error("Explicit evaluation permission and fresh output required")
    from .sapiens_cpu import CPUModel
    start=time.monotonic()
    model,revision,license=resolve(a.candidate)
    rows=screening_cases()
    student=CPUModel(model,revision,True,device="cpu")
    evaluation=summarize(asyncio.run(run_screen(student,rows)))
    report={"model":model,"revision":revision,"license":license,
            "screen_sha256":digest(rows),"mode":"neural_only",
            "max_output_tokens":48,"evaluation":evaluation,
            "seconds":time.monotonic()-start,"training_performed":False,
            "automatic_promotion":False,"external_validation":False}
    with a.output.open("x",encoding="utf-8") as f:
        json.dump(report,f,indent=2,ensure_ascii=False)
    print(json.dumps(report,indent=2,ensure_ascii=False))

if __name__=="__main__":
    main()
