"""Controlled replay of original training tasks; evaluation data never enters replay."""
import argparse
import hashlib
import json
from pathlib import Path
from collections import Counter
from .sapiens_curriculum import generate,validate,digest,canonical
from .sapiens_training import score

def checked_outputs(rows,outputs):
    if not isinstance(outputs,list) or len(outputs)!=len(rows):
        raise ValueError("Complete output set required")
    if any(not isinstance(x,dict) or set(x)!={"id","output"} or not isinstance(x["output"],str) or len(x["output"])>4096 for x in outputs):
        raise ValueError("Invalid output record")
    mapping={x["id"]:x["output"] for x in outputs}
    if len(mapping)!=len(rows) or set(mapping)!={r["id"] for r in rows}:
        raise ValueError("Unexpected, duplicate or missing task ID")
    return {r["id"]:score(mapping[r["id"]],r) for r in rows}

def replay(outputs):
    splits=generate()
    manifest=validate(splits)
    train=splits["train"]
    results=checked_outputs(train,outputs)
    # Preserve every original example; add at most one replay for each failure.
    # Only canonical chosen/rejected targets are exported, never model output.
    rows=[]
    errors=Counter()
    for r in train:
        failed=not results[r["id"]]["correct"]
        if failed:
            errors[r["family"]]+=1
        for copy in range(2 if failed else 1):
            rows.append({"id":r["id"],"copy":copy,"prompt":r["prompt"],"completion":r["chosen"],"family":r["family"],"language":r["language"]})
    return rows,{"version":"continual-replay-v1","source_corpus_sha256":manifest["corpus_sha256"],
                 "diagnostic_sha256":digest(outputs),"replay_sha256":digest(rows),
                 "base_examples":len(train),"repeated_errors":sum(errors.values()),
                 "errors_by_family":dict(errors),"total":len(rows),
                 "validation_or_transfer_used_for_training":False,"training_performed":False}

def retention(before,after):
    splits=generate()
    manifest=validate(splits)
    if set(before)!={"validation","transfer"} or set(after)!=set(before):
        raise ValueError("Both evaluation splits required")
    report={}
    checks={}
    for name in ("validation","transfer"):
        rows=splits[name]
        b=checked_outputs(rows,before[name])
        a=checked_outputs(rows,after[name])
        families={}
        for family in sorted({r["family"] for r in rows}):
            ids=[r["id"] for r in rows if r["family"]==family]
            families[family]={"total":len(ids),"before":sum(b[i]["correct"] for i in ids),"after":sum(a[i]["correct"] for i in ids),
                              "lost":sum(b[i]["correct"] and not a[i]["correct"] for i in ids)}
        correct_before=sum(v["correct"] for v in b.values())
        correct_after=sum(v["correct"] for v in a.values())
        lost=sum(b[i]["correct"] and not a[i]["correct"] for i in b)
        report[name]={"total":len(rows),"before":correct_before,"after":correct_after,"lost":lost,"families":families}
        checks[name+"_no_lost_cases"]=lost==0
        checks[name+"_minimum"]=correct_after>=36
        checks[name+"_gain"]=correct_after>correct_before
    return {"corpus_sha256":manifest["corpus_sha256"],"before_sha256":digest(before),"after_sha256":digest(after),
            "splits":report,"checks":checks,"internal_gate_passed":all(checks.values()),
            "external_quality_gate_passed":False,"automatic_promotion":False,
            "independent_model_execution_verified":False}

def read_json(path):
    with Path(path).open("rb") as f:
        raw=f.read(4*1024*1024+1)
    if len(raw)>4*1024*1024:
        raise ValueError("Diagnostic exceeds 4 MiB")
    return json.loads(raw)

def export_replay(outputs,directory):
    rows,manifest=replay(outputs)
    directory=Path(directory)
    directory.mkdir(parents=True,exist_ok=True)
    raw="".join(canonical(row)+"\n" for row in rows).encode("utf-8")
    manifest["file_sha256"]=hashlib.sha256(raw).hexdigest()
    # Refuse overwrites so earlier experimental artifacts remain available.
    with (directory/"replay.jsonl").open("xb") as f:
        f.write(raw)
    with (directory/"manifest.json").open("x",encoding="utf-8") as f:
        json.dump(manifest,f,indent=2,ensure_ascii=False)
    return manifest

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    r=sub.add_parser("replay")
    r.add_argument("diagnostic",type=Path)
    r.add_argument("--output",type=Path,required=True)
    e=sub.add_parser("retention")
    e.add_argument("before",type=Path)
    e.add_argument("after",type=Path)
    a=p.parse_args()
    try:
        result=export_replay(read_json(a.diagnostic),a.output) if a.action=="replay" else retention(read_json(a.before),read_json(a.after))
    except (OSError,ValueError,TypeError,KeyError) as exc:
        p.exit(2,str(exc)+"\n")
    print(json.dumps(result,indent=2,ensure_ascii=False))

if __name__=="__main__":
    main()
