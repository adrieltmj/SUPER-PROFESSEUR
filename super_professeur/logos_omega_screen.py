"""OMEGA bounded neural screening; never use audit cases for model selection."""
import argparse
import asyncio
import json
import time
from pathlib import Path
from .contracts import ModelRequest
from .providers import ProviderError
from .logos_omega_foundation import suite,DOMAINS,LANGS,parse,expected,digest
from .logos_expansion import BASE_SHA,V3_SHA
from .logos_retention import restore
from .sapiens_training import MODEL,REVISION

def screening_cases(per_cell=2):
    if type(per_cell) is not int or not 1<=per_cell<=4:
        raise ValueError("Screening size out of bounds")
    rows=suite()["development"]
    return [r for d in DOMAINS for l in LANGS
            for r in [x for x in rows if x["domain"]==d and x["language"]==l][:per_cell]]

async def run_screen(student,rows):
    records=[]
    for r in rows:
        try:
            raw=(await student.generate(ModelRequest(r["prompt"],48))).text
        except ProviderError:
            raw=""
        value=parse(raw,r["domain"])
        records.append({"id":r["id"],"domain":r["domain"],"language":r["language"],
                        "raw":raw,"correct":value is not None and value==expected(r["domain"],r["parameters"])})
    return records

def summarize(records):
    return {"total":len(records),"correct":sum(r["correct"] for r in records),
            "domains":{d:{"total":sum(r["domain"]==d for r in records),
                          "correct":sum(r["domain"]==d and r["correct"] for r in records)} for d in DOMAINS},
            "records":records,"screening_only":True,"expert_gate_passed":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--v3",type=Path,required=True)
    p.add_argument("--confirm-evaluation",action="store_true")
    a=p.parse_args()
    if not a.confirm_evaluation or a.output.exists():
        p.error("Explicit permission and new output required")
    from .sapiens_cpu import CPUModel
    started=time.monotonic()
    rows=screening_cases()
    student=CPUModel(MODEL,REVISION,True,device="cpu")
    base=summarize(asyncio.run(run_screen(student,rows)))
    restore(student,a.v3,adapter_sha256=V3_SHA,base_sha256=BASE_SHA)
    adapted=summarize(asyncio.run(run_screen(student,rows)))
    report={"model":MODEL,"revision":REVISION,"mode":"neural_only",
            "screen_sha256":digest(rows),"base":base,"v3":adapted,
            "seconds":time.monotonic()-started,"training_performed":False,
            "automatic_promotion":False,"external_validation":False}
    with a.output.open("x",encoding="utf-8") as f:
        json.dump(report,f,indent=2,ensure_ascii=False)
    print(json.dumps(report,indent=2,ensure_ascii=False))

if __name__=="__main__":
    main()
