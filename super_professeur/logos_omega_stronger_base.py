"""G3 bounded stronger-base screen, matched to prior OMEGA development protocol.

No training, paid infrastructure or audit queries. The selection threshold is
predeclared before inference. Stop early on insufficient diagnostic evidence.
"""
import argparse
import asyncio
import json
import re
import time
from pathlib import Path
from .logos_omega_pretrained_pilot import partitions,probe,append_record,MAX_OUTPUT
from .logos_omega_foundation import digest,parse,expected
from .logos_omega_rescore import tolerant

MODEL="Qwen/Qwen2.5-1.5B-Instruct"
MATH_MODEL="Qwen/Qwen2.5-Math-1.5B-Instruct"
MIN_DIAGNOSTIC=3
MIN_RESERVED=3

def score(rows,records):
    if [r["id"] for r in rows]!=[r["id"] for r in records]:
        raise ValueError("Matched complete partition required")
    strict=tolerant_correct=0
    for row,rec in zip(rows,records):
        target=expected(row["domain"],row["parameters"])
        strict+=int(parse(rec["raw"],row["domain"])==target)
        tolerant_correct+=int(tolerant(rec["raw"],row["domain"])==target)
    return {"total":len(rows),"strict_correct":strict,"tolerant_correct":tolerant_correct}

def decision(diagnostic,reserved=None):
    if diagnostic["total"]!=12:
        raise ValueError("Complete diagnostic required")
    if diagnostic["strict_correct"]<MIN_DIAGNOSTIC:
        return "stop_insufficient_diagnostic"
    if reserved is None:
        return "evaluate_reserved"
    if reserved["total"]!=12:
        raise ValueError("Complete reserved subset required")
    return "eligible_for_further_review" if reserved["strict_correct"]>=MIN_RESERVED else "reject_reserved"

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--confirm-evaluation",action="store_true")
    p.add_argument("--candidate",choices=("general","math"),default="general")
    a=p.parse_args()
    if not a.confirm_evaluation or a.output.exists():
        p.error("Explicit permission and new output required")
    root=a.output
    root.mkdir(parents=True)
    start=time.monotonic()
    from huggingface_hub import HfApi
    model=MODEL if a.candidate=="general" else MATH_MODEL
    info=HfApi().model_info(model,token=False)
    revision=info.sha
    license=getattr(info.card_data,"license",None)
    if not isinstance(revision,str) or not re.fullmatch("[0-9a-f]{40}",revision) or license not in ("apache-2.0","mit"):
        raise ValueError("Checkpoint and license review required")
    groups=partitions()
    result={"model":model,"revision":revision,"license":license,"partition_sha256":digest(groups),
            "max_output_tokens":MAX_OUTPUT,"mode":"neural_only",
            "protocol":"omega-g3-stronger-base-v1","minimum_diagnostic":MIN_DIAGNOSTIC,
            "minimum_reserved":MIN_RESERVED,"training_performed":False,
            "external_validation":False,"automatic_promotion":False}
    append_record(root/"progress.jsonl",{"stage":"loading",**result})
    from .sapiens_cpu import CPUModel
    student=CPUModel(model,revision,True,device="cpu")
    append_record(root/"progress.jsonl",{"stage":"loaded","seconds":time.monotonic()-start})
    records=asyncio.run(probe(student,{"diagnostic":groups["diagnostic"]},"base",root/"predictions.jsonl"))
    d=score(groups["diagnostic"],records["diagnostic"])
    result.update(diagnostic=d,reserved=None,decision=decision(d))
    append_record(root/"progress.jsonl",{"stage":"diagnostic_complete",**result})
    if result["decision"]=="evaluate_reserved":
        records=asyncio.run(probe(student,{"reserved":groups["reserved"]},"base",root/"predictions.jsonl"))
        r=score(groups["reserved"],records["reserved"])
        result.update(reserved=r,decision=decision(d,r))
    result["seconds"]=time.monotonic()-start
    (root/"report.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps(result,indent=2))

if __name__=="__main__":
    main()
