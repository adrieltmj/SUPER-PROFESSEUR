"""Canonical multi-task export and paired grading, independent of GPU libraries."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import tempfile
import unicodedata
from .science import canonical,digest
from .math_tools import rational
from . import sapiens_curriculum as arithmetic
from . import sapiens_universal as universal
from . import sapiens_advanced as advanced
from . import sapiens_deep_curriculum as deep
from .sapiens_training import score

VERSION="sapiens-unified-v1"
SOURCES={"indexed":arithmetic,"universal":universal,"advanced":advanced,"deep":deep}

def normalized(text):
    return " ".join(unicodedata.normalize("NFKC",text).casefold().split())

def prepare(source,row):
    lang=row["language"]
    if source=="indexed":
        prompt=row["prompt"];completion=row["chosen"]
    elif source=="universal":
        suffix="Réponds en JSON avec answer (fraction ou entier sous forme de chaîne) et unit." if lang=="fr" else "Return JSON with answer (fraction or integer string) and unit."
        prompt=row["question"]+"\n"+suffix+"\nunit: "+row["unit"]
        completion=canonical({"answer":row["expected"],"unit":row["unit"]})
    elif source=="advanced":
        suffix="Retourne JSON avec steps dans l'ordre demandé : key, answer et unit. Les réponses sont des chaînes rationnelles." if lang=="fr" else "Return JSON with ordered steps: key, answer and unit. Answers are rational strings."
        prompt=row["question"]+"\n"+suffix+"\n"+canonical([{"key":s["key"],"unit":s["unit"]} for s in row["steps"]])
        completion=canonical({"steps":[{k:s[k] for k in ("key","answer","unit")} for s in row["steps"]]})
    else:
        prompt=row["prompt"];completion=canonical(row["answer"])
    return {"id":source+":"+row["id"],"source":source,"domain":row.get("domain","arithmetic"),"family":row["family"],
            "language":lang,"prompt":prompt,"completion":completion}

def build():
    rows={k:[] for k in ("train","validation","transfer")};original={};manifests={};seen=set();questions={}
    for name,mod in SOURCES.items():
        splits=mod.generate()
        manifests[name]=mod.validate(splits)["corpus_sha256"]
        for split,items in splits.items():
            for row in items:
                r=prepare(name,row)
                if r["id"] in original:raise ValueError("Duplicate ID")
                key=normalized(r["prompt"])
                if key in seen:raise ValueError("Duplicate normalized prompt")
                seen.add(key)
                raw=normalized(row.get("question",row.get("prompt","")))
                if raw in questions and questions[raw]!=split:raise ValueError("Cross-split question overlap")
                questions[raw]=split
                rows[split].append(r);original[r["id"]]=row
    counts={k:len(v) for k,v in rows.items()}
    if counts!={"train":2016,"validation":504,"transfer":504}:raise ValueError("Unexpected corpus counts")
    manifest={"version":VERSION,"counts":counts,"source_sha256":manifests,"corpus_sha256":digest(rows),
              "exact_normalized_prompt_duplicates":0,"semantic_contamination_excluded":False,
              "external_benchmark_used":False,"training_performed":False}
    return rows,original,manifest

def grade_one(row,original,output):
    if not isinstance(output,str) or len(output)>8192:return False
    try:
        source=row["source"]
        if source=="indexed":return score(output,original)["correct"]
        value=json.loads(output)
        if not isinstance(value,dict):return False
        if source=="universal":
            return set(value)=={"answer","unit"} and value["unit"]==original["unit"] and rational(value["answer"])==rational(original["expected"])
        if source=="advanced":
            if set(value)!={"steps"} or not isinstance(value["steps"],list) or len(value["steps"])!=len(original["steps"]):return False
            return all(isinstance(a,dict) and set(a)=={"key","answer","unit"} and a["key"]==b["key"] and a["unit"]==b["unit"] and rational(a["answer"])==rational(b["answer"]) for a,b in zip(value["steps"],original["steps"]))
        return deep.accepts(original["family"],original["problem"],value)
    except (ValueError,TypeError,KeyError,RecursionError):return False

def grade(split,outputs):
    if split not in ("validation","transfer"):raise ValueError("Evaluation split required")
    rows,original,manifest=build()
    expected=rows[split]
    if not isinstance(outputs,list) or len(outputs)!=len(expected):raise ValueError("Complete outputs required")
    found={}
    for item in outputs:
        if not isinstance(item,dict) or set(item)!={"id","output"} or not isinstance(item["id"],str) or item["id"] in found or not isinstance(item["output"],str) or len(item["output"])>8192:
            raise ValueError("Invalid output record")
        found[item["id"]]=item["output"]
    if set(found)!={r["id"] for r in expected}:raise ValueError("Unexpected IDs")
    stats={};results=[]
    for r in expected:
        correct=grade_one(r,original[r["id"]],found[r["id"]])
        group=stats.setdefault(r["source"],{"total":0,"correct":0})
        group["total"]+=1;group["correct"]+=int(correct)
        results.append({"id":r["id"],"correct":bool(correct)})
    return {"split":split,"sources":stats,"total":len(results),"correct":sum(r["correct"] for r in results),"records":results,
            "corpus_sha256":manifest["corpus_sha256"],"output_sha256":digest(outputs),"independent_execution_verified":False}

def export(destination):
    destination=Path(destination)
    if destination.exists():raise FileExistsError(destination)
    destination.parent.mkdir(parents=True,exist_ok=True)
    rows,_,manifest=build();hashes={}
    with tempfile.TemporaryDirectory(dir=destination.parent,prefix=".unified-") as temp:
        stage=Path(temp)/"dataset";stage.mkdir()
        def write(name,items):
            raw="".join(canonical(r)+"\n" for r in items).encode()
            (stage/name).write_bytes(raw);hashes[name]=hashlib.sha256(raw).hexdigest()
        for name,items in rows.items():
            if name=="train":write("train.jsonl",items)
            else:
                write(name+".jsonl",[{k:v for k,v in r.items() if k!="completion"} for r in items])
                write(name+"_keys.jsonl",[{"id":r["id"],"completion":r["completion"]} for r in items])
        manifest["files_sha256"]=hashes
        (stage/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
        stage.rename(destination)
    return manifest

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    sub.add_parser("export").add_argument("destination",type=Path)
    g=sub.add_parser("grade");g.add_argument("split",choices=("validation","transfer"));g.add_argument("outputs",type=Path)
    a=p.parse_args()
    if a.action=="export":result=export(a.destination)
    else:
        with a.outputs.open("rb") as f:raw=f.read(6*1024*1024+1)
        if len(raw)>6*1024*1024:p.error("Outputs exceed limit")
        result=grade(a.split,json.loads(raw))
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=="__main__":main()
