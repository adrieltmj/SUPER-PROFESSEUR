"""Bounded new-model screening using the exact pretrained pilot protocol.

Model resolution is explicit and immutable. No audit partition, training,
model promotion, or tool-assisted answers. Partial outputs survive timeout.
"""
import argparse
import asyncio
import json
import re
import time
from pathlib import Path
from .logos_omega_pretrained_pilot import partitions,probe,append_record,MAX_OUTPUT
from .logos_omega_foundation import digest,parse,expected

MODEL="Qwen/Qwen2.5-0.5B-Instruct"

def summary(groups,records):
    out={}
    for name,rows in groups.items():
        actual=records[name]
        if [r["id"] for r in rows]!=[r["id"] for r in actual]:
            raise ValueError("Incomplete or mismatched screening")
        per_domain={}
        for row,rec in zip(rows,actual):
            v=parse(rec["raw"],row["domain"])
            cell=per_domain.setdefault(row["domain"],{"total":0,"correct":0,"format_valid":0})
            cell["total"]+=1
            cell["correct"]+=int(v is not None and v==expected(row["domain"],row["parameters"]))
            cell["format_valid"]+=int(v is not None)
        out[name]={"total":len(rows),"correct":sum(x["correct"] for x in per_domain.values()),
                   "format_valid":sum(x["format_valid"] for x in per_domain.values()),"domains":per_domain}
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--confirm-evaluation",action="store_true")
    a=p.parse_args()
    if not a.confirm_evaluation or a.output.exists():
        p.error("Explicit permission and fresh output required")
    root=a.output
    root.mkdir(parents=True)
    start=time.monotonic()
    from huggingface_hub import HfApi
    info=HfApi().model_info(MODEL,token=False)
    revision=info.sha
    license=getattr(info.card_data,"license",None)
    if not isinstance(revision,str) or not re.fullmatch("[0-9a-f]{40}",revision) or license not in ("apache-2.0","mit"):
        raise ValueError("Checkpoint or license review required")
    append_record(root/"progress.jsonl",{"stage":"loading","model":MODEL,"revision":revision,"license":license})
    from .sapiens_cpu import CPUModel
    student=CPUModel(MODEL,revision,True,device="cpu")
    append_record(root/"progress.jsonl",{"stage":"loaded","seconds":time.monotonic()-start})
    groups=partitions()
    records=asyncio.run(probe(student,groups,"base",root/"predictions.jsonl"))
    result={"model":MODEL,"revision":revision,"license":license,"mode":"neural_only",
            "protocol":"omega-peft-360m-v1-compatible-base","partition_sha256":digest(groups),
            "max_output_tokens":MAX_OUTPUT,"metrics":summary(groups,records),
            "seconds":time.monotonic()-start,"training_performed":False,
            "external_validation":False,"automatic_promotion":False}
    (root/"report.json").write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding="utf-8")
    print(json.dumps(result,indent=2))

if __name__=="__main__":
    main()
