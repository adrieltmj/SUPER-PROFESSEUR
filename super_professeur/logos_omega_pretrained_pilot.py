"""First pretrained OMEGA PEFT pilot, not an expert certification.

Fixed known Apache-2.0 checkpoint, two disjoint development subsets, paired
raw outputs, explicit no-tool mode. Never use the public audit partition to
select examples. Preserve partial evidence even when a CPU timeout occurs.
"""
import argparse
import asyncio
import json
import time
from pathlib import Path
from .logos_omega_foundation import suite,DOMAINS,LANGS,parse,expected,digest
from .logos_omega_system import select,neural_plan,checkpoint
from .logos_omega_neural import train
from .contracts import ModelRequest
from .providers import ProviderError

MODEL="HuggingFaceTB/SmolLM2-360M-Instruct"
REVISION="a10cc1512eabd3dde888204e902eca88bddb4951"
LICENSE="apache-2.0"
MAX_OUTPUT=64

def partitions():
    rows=suite()["development"]
    diagnostic=[];transfer=[]
    for d in DOMAINS:
        for l in LANGS:
            cell=[r for r in rows if r["domain"]==d and r["language"]==l]
            diagnostic.append(cell[0])
            transfer.append(cell[2])
    return {"diagnostic":diagnostic,"reserved":transfer}

def prompt(row):
    # Same revised instructions before and after; not the older 48-token protocol.
    p=row["prompt"]
    p=p.replace(" Réponds uniquement par la valeur exacte avec son unité si nécessaire.",
                " Montre brièvement le calcul, puis termine par Réponse : valeur exacte avec unité si nécessaire.")
    return p.replace(" Reply only with the exact value and its unit if required.",
                     " Show a short calculation, then end with Answer: exact value with unit if required.")

def append_record(path,record):
    with path.open("a",encoding="utf-8") as f:
        f.write(json.dumps(record,ensure_ascii=False)+"\n")
        f.flush()

async def probe(student,groups,stage,path):
    results={}
    for split,rows in groups.items():
        results[split]=[]
        for row in rows:
            started=time.monotonic()
            try:
                raw=(await student.generate(ModelRequest(prompt(row),MAX_OUTPUT))).text
            except ProviderError:
                raw=""
            value=parse(raw,row["domain"])
            record={"id":row["id"],"domain":row["domain"],"language":row["language"],
                    "raw":raw,"correct":value is not None and value==expected(row["domain"],row["parameters"]),
                    "format_valid":value is not None,"seconds":time.monotonic()-started}
            append_record(path,{"stage":stage,"partition":split,**record})
            results[split].append(record)
    return results

def compare(groups,before,after):
    results={}
    for name,rows in groups.items():
        ids=[r["id"] for r in rows]
        if [r["id"] for r in before[name]]!=ids or [r["id"] for r in after[name]]!=ids:
            raise ValueError("Mismatched paired evidence")
        def recheck(record,row):
            v=parse(record["raw"],row["domain"])
            return v is not None and v==expected(row["domain"],row["parameters"])
        old=[recheck(r,q) for r,q in zip(before[name],rows)]
        new=[recheck(r,q) for r,q in zip(after[name],rows)]
        results[name]={"total":len(rows),"before":sum(old),"after":sum(new),
                       "gains":sum(not a and b for a,b in zip(old,new)),
                       "regressions":sum(a and not b for a,b in zip(old,new)),
                       "format_before":sum(parse(r["raw"],q["domain"]) is not None for r,q in zip(before[name],rows)),
                       "format_after":sum(parse(r["raw"],q["domain"]) is not None for r,q in zip(after[name],rows))}
    return results

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--confirm-training",action="store_true")
    a=p.parse_args()
    if not a.confirm_training or a.output.exists():
        p.error("Explicit training permission and new output required")
    root=a.output
    root.mkdir(parents=True)
    start=time.monotonic()
    groups=partitions()
    from huggingface_hub import HfApi
    info=HfApi().model_info(MODEL,revision=REVISION,token=False)
    if info.sha!=REVISION or getattr(info.card_data,"license",None)!=LICENSE:
        raise ValueError("Checkpoint or license mismatch")
    append_record(root/"progress.jsonl",{"stage":"model_loading","model":MODEL,"revision":REVISION})
    from .sapiens_cpu import CPUModel
    student=CPUModel(MODEL,REVISION,True,device="cpu")
    append_record(root/"progress.jsonl",{"stage":"model_loaded","seconds":time.monotonic()-start})
    before=asyncio.run(probe(student,groups,"before",root/"predictions.jsonl"))
    selection=select({r["id"]:r["raw"] for r in before["diagnostic"]},budget=36)
    plan=neural_plan(selection,model=MODEL,revision=REVISION,license=LICENSE,
                     epochs=2,rank=16,learning_rate=.0003,token_budget=16384,tokenizer=student.tokenizer)
    checkpoint(root/"curriculum.json",selection,plan)
    append_record(root/"progress.jsonl",{"stage":"training_start","plan":plan})
    report=train(student,selection,plan,root/"experiment",confirm_training=True)
    append_record(root/"progress.jsonl",{"stage":"training_complete","steps":report["optimizer_steps"]})
    after=asyncio.run(probe(student,groups,"after",root/"predictions.jsonl"))
    result={"model":MODEL,"revision":REVISION,"license":LICENSE,"mode":"neural_only",
            "protocol":"omega-peft-360m-v1","max_output_tokens":MAX_OUTPUT,
            "partition_sha256":digest(groups),"metrics":compare(groups,before,after),
            "training":{k:v for k,v in report.items() if k!="losses"},
            "before":before,"after":after,"seconds":time.monotonic()-start,
            "public_development_only":True,"external_validation":False,"automatic_promotion":False}
    (root/"report.json").write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k not in ("before","after")},indent=2))

if __name__=="__main__":
    main()
