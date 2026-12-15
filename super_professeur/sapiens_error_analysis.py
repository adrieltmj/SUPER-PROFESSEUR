"""Diagnose unified model outputs; replay uses training records only."""
import argparse
from collections import Counter
import json
from pathlib import Path
from .science import digest,canonical
from .sapiens_unified import build,grade_one
from .sapiens_multitask_gpu import read_json

def analyze(split,outputs):
    rows,original,manifest=build()
    if split not in rows:raise ValueError("Unknown split")
    expected=rows[split];found={}
    if not isinstance(outputs,list) or len(outputs)!=len(expected):raise ValueError("Complete output set required")
    for o in outputs:
        if not isinstance(o,dict) or set(o)!={"id","output"} or not isinstance(o["id"],str) or o["id"] in found or not isinstance(o["output"],str) or len(o["output"])>8192:raise ValueError("Invalid output")
        found[o["id"]]=o["output"]
    if set(found)!={r["id"] for r in expected}:raise ValueError("Unexpected IDs")
    groups={};errors=[]
    for r in expected:
        text=found[r["id"]];ok=grade_one(r,original[r["id"]],text)
        key=r["source"]+"/"+r["family"]+"/"+r["language"]
        counts=groups.setdefault(key,Counter())
        counts["total"]+=1;counts["correct"]+=int(ok)
        if ok:continue
        if not text.strip():reason="empty"
        elif r["source"]=="indexed":reason="expression_or_answer_invalid"
        else:
            try:
                parsed=json.loads(text)
                reason="structured_answer_rejected" if isinstance(parsed,dict) else "wrong_json_type"
            except (ValueError,RecursionError):reason="invalid_json"
        counts[reason]+=1;errors.append({"id":r["id"],"category":reason,"group":key})
    report={"split":split,"corpus_sha256":manifest["corpus_sha256"],"outputs_sha256":digest(outputs),
            "groups":{k:dict(v) for k,v in groups.items()},"errors":errors,"total":len(expected),
            "correct":len(expected)-len(errors),"semantic_error_diagnosis_verified":False}
    return report

def replay(outputs):
    report=analyze("train",outputs)
    rows,_,manifest=build()
    failed={r["id"] for r in report["errors"]}
    result=[r|{"copy":0} for r in rows["train"]]+[r|{"copy":1} for r in rows["train"] if r["id"] in failed]
    return result,{"source_corpus_sha256":manifest["corpus_sha256"],"replay_sha256":digest(result),
                   "examples":len(result),"extra_training_examples":len(failed),
                   "validation_or_transfer_used_for_training":False,"training_performed":False}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    a=sub.add_parser("analyze");a.add_argument("split",choices=("train","validation","transfer"));a.add_argument("outputs",type=Path)
    r=sub.add_parser("replay");r.add_argument("outputs",type=Path);r.add_argument("destination",type=Path)
    a=p.parse_args();outputs=read_json(a.outputs,32*1024**2)
    if a.action=="analyze":report=analyze(a.split,outputs)
    else:
        rows,report=replay(outputs)
        with a.destination.open("x",encoding="utf-8") as f:
            for row in rows:f.write(canonical(row)+"\n")
    print(json.dumps(report,indent=2,ensure_ascii=False))
if __name__=="__main__":main()
