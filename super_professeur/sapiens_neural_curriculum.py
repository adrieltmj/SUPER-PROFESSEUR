"""Paired reference-selection curriculum for a fresh-base neural experiment.

Only local editorial supervision. Historical concepts are not independently unseen.
No training, downloads, or promotion in this module.
"""
import argparse
from collections import defaultdict,Counter
import hashlib
import json
from pathlib import Path
from .knowledge import SEEDS,terms
from .sapiens_knowledge_pilot import split_documents

SEED="sapiens-neural-evolution-i"
PARTS=("train","validation","test","additional_holdout")
MAX_ROWS=512

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()).hexdigest()

def partitions(docs=SEEDS):
    historical=split_documents(docs)
    groups=defaultdict(list)
    for doc in historical["train"]:groups[doc.domain].append(doc)
    result={"train":[],"validation":historical["validation"],"test":historical["test"],"additional_holdout":[]}
    for domain,group in sorted(groups.items()):
        ordered=sorted(group,key=lambda d:(digest([SEED,d.id]),d.id))
        if len(ordered)<3:
            raise ValueError("Insufficient training concepts after reservation")
        result["additional_holdout"].append(ordered[0])
        result["train"].extend(ordered[1:])
    return result

def hard_negative(target,train):
    candidates=[d for d in train if d.domain==target.domain and d.id!=target.id and d.body.strip()!=target.body.strip()]
    if not candidates:raise ValueError("Distinct same-domain distractor required")
    q=terms(target.title+" "+target.body)
    def rank(doc):
        other=terms(doc.title+" "+doc.body)
        # Integer overlap with deterministic tie-break. Not semantic similarity.
        return (-len(q&other),digest([SEED,target.id,doc.id]),doc.id)
    return min(candidates,key=rank)

def pair(target,negative,part):
    if part not in PARTS or target.id==negative.id or target.domain!=negative.domain:
        raise ValueError("Invalid contrastive pair")
    instruction={
        "train":"Quel passage correspond le mieux à la notion",
        "validation":"Identifie le passage qui décrit la notion",
        "test":"Choisis le texte le plus directement lié à la notion",
        "additional_holdout":"Parmi ces deux descriptions, laquelle correspond à la notion",
    }[part]
    result=[]
    for reverse in (False,True):
        docs=(negative,target) if reverse else (target,negative)
        label="B" if reverse else "A"
        prompt=(f"{instruction} « {target.title} » ?\n"
                f"A : {docs[0].body}\nB : {docs[1].body}\nRéponds uniquement par A ou B.")
        if len(prompt)>6000:raise ValueError("Prompt character budget exceeded")
        result.append({"id":target.id+":"+label,"pair_id":target.id,"concept":target.id,
                       "domain":target.domain,"document_ids":[d.id for d in docs],
                       "prompt":prompt,"chosen":label,"rejected":"A" if reverse else "B",
                       "task":"selection","partition":part})
    return result

def validate(splits,rows):
    if set(splits)!=set(PARTS) or set(rows)!=set(PARTS):
        raise ValueError("Invalid partition names")
    all_ids=[d.id for part in PARTS for d in splits[part]]
    if len(all_ids)!=len(set(all_ids)):
        raise ValueError("Concept partition overlap")
    by_id={d.id:d for part in PARTS for d in splits[part]}
    train_ids={d.id for d in splits["train"]}
    prompts=set();ids=set()
    for part in PARTS:
        expected={d.id for d in splits[part]}
        actual=set()
        if len(rows[part])!=2*len(expected):
            raise ValueError("Pair count mismatch")
        for a,b in zip(rows[part][::2],rows[part][1::2]):
            ident=a["concept"]
            if ident not in expected or ident in actual or b["concept"]!=ident:
                raise ValueError("Unexpected target concept")
            actual.add(ident)
            if len(a["document_ids"])!=2 or a["document_ids"][0]!=ident:
                raise ValueError("Invalid document order")
            negative=a["document_ids"][1]
            if negative not in train_ids or negative==ident:
                raise ValueError("Held-out distractor or repeated target")
            if [a,b]!=pair(by_id[ident],by_id[negative],part):
                raise ValueError("Mirrored pair or label mismatch")
            for row in (a,b):
                if row["id"] in ids or row["prompt"] in prompts:
                    raise ValueError("Duplicate ID or prompt")
                ids.add(row["id"]);prompts.add(row["prompt"])
        if actual!=expected or Counter(r["chosen"] for r in rows[part])!={"A":len(expected),"B":len(expected)}:
            raise ValueError("Unbalanced partition")
    if not 1<=len(rows["train"])<=MAX_ROWS:
        raise ValueError("Training row budget exceeded")
    return {"seed":SEED,"documents":{k:[{"id":d.id,"sha256":d.digest} for d in splits[k]] for k in PARTS},
            "concept_counts":{k:len(splits[k]) for k in PARTS},"row_counts":{k:len(rows[k]) for k in PARTS},
            "row_sha256":{k:digest(rows[k]) for k in PARTS},
            "heldout_document_leakage":False,"paired_order_balanced":True,
            "training_performed":False,"independent_validation":False}

def build_data(docs=SEEDS):
    splits=partitions(docs)
    rows={k:[r for target in splits[k] for r in pair(target,hard_negative(target,splits["train"]),k)] for k in PARTS}
    return rows,validate(splits,rows)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path)
    args=p.parse_args()
    rows,manifest=build_data()
    if args.output:
        args.output.mkdir(parents=True,exist_ok=False)
        for name,content in {**rows,"manifest":manifest}.items():
            (args.output/(name+".json")).write_text(json.dumps(content,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in manifest.items() if k!="documents"},indent=2))
    return 0

if __name__=="__main__":raise SystemExit(main())
