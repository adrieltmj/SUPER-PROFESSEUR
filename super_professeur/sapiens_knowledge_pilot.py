"""Separate CPU LoRA experiment on the 250-concept editorial corpus.

Measures reproduction and source selection, not scientific correctness.
No promotion, no modification of the production adapter or SAPIENS gates.
"""
import argparse
import asyncio
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
from .knowledge import SEEDS, terms
from .contracts import ModelRequest
from .providers import ProviderError
from .sapiens_training import MODEL, REVISION, RANK, ALPHA, train, encode

SEED = "knowledge-pilot-v1"

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def first_sentence(doc):
    return re.split(r"(?<=[.!?])\s+",doc.body.strip(),maxsplit=1)[0]

def split_documents(docs=SEEDS):
    groups=defaultdict(list)
    for doc in docs:
        if doc.status!="curated_reference" or not doc.reviewer:
            raise ValueError("Only editorial references")
        groups[doc.domain].append(doc)
    result={"train":[],"validation":[],"test":[]}
    for domain,group in sorted(groups.items()):
        ordered=sorted(group,key=lambda d:digest([SEED,d.id]))
        if len(ordered)<3:
            raise ValueError("Domain needs three distinct concepts")
        result["validation"].append(ordered[0])
        result["test"].append(ordered[1])
        result["train"].extend(ordered[2:])
    ids=[doc.id for group in result.values() for doc in group]
    if len(ids)!=len(set(ids)):
        raise ValueError("Duplicate concept")
    return result

def recall(doc,alternate=False):
    prompt=(f"Donne une définition courte, en une seule phrase, de cette notion : {doc.title}."
            if alternate else f"Explique en une phrase la notion suivante : {doc.title}.")
    return {"id":doc.id+(":recall-alt" if alternate else ":recall"),
            "concept":doc.id,"domain":doc.domain,"task":"recall","prompt":prompt,
            "chosen":first_sentence(doc),"document_ids":[doc.id]}

def select(doc,distractor,reverse=False):
    if doc.id==distractor.id or doc.domain!=distractor.domain:
        raise ValueError("Use a distinct same-domain distractor")
    pair=(distractor,doc) if reverse else (doc,distractor)
    prompt=(f"Question : quel extrait explique le mieux « {doc.title} » ?\n"
            f"A : {first_sentence(pair[0])}\nB : {first_sentence(pair[1])}\n"
            "Réponds uniquement par A ou B.")
    return {"id":doc.id+(":select-B" if reverse else ":select-A"),"concept":doc.id,
            "domain":doc.domain,"task":"selection","prompt":prompt,
            "chosen":"B" if reverse else "A","document_ids":[x.id for x in pair]}

def build_data():
    splits=split_documents()
    by_domain=defaultdict(list)
    for doc in splits["train"]:by_domain[doc.domain].append(doc)
    def distractor(doc):
        eligible=[d for d in by_domain[doc.domain] if d.id!=doc.id]
        if not eligible:raise ValueError("No training distractor")
        return min(eligible,key=lambda d:digest([SEED,doc.id,d.id]))
    training=[]
    for index,doc in enumerate(splits["train"]):
        training.extend((recall(doc),select(doc,distractor(doc),bool(index%2))))
    evaluation={}
    for part in ("validation","test"):
        evaluation[part+"_selection"]=[select(d,distractor(d),rev) for d in splits[part] for rev in (False,True)]
    evaluation["learned_recall"]=[recall(by_domain[domain][0],True) for domain in sorted(by_domain)]
    evaluation["unseen_recall"]=[recall(d,True) for d in splits["test"]]
    train_ids={d.id for d in splits["train"]}
    heldout={d.id for part in ("validation","test") for d in splits[part]}
    if train_ids & heldout or any(set(r["document_ids"]) & heldout for r in training):
        raise ValueError("Held-out document leakage")
    if len(training)>512 or len({r["id"] for r in training})!=len(training):
        raise ValueError("Training budget or duplicate rows")
    if {r["prompt"] for r in training} & {r["prompt"] for group in evaluation.values() for r in group}:
        raise ValueError("Evaluation prompt leakage")
    manifest={"documents":{name:[{"id":d.id,"sha256":d.digest} for d in docs] for name,docs in splits.items()},
              "training_sha256":digest(training),"evaluation_sha256":digest(evaluation),
              "training_examples":len(training),"evaluation_examples":{k:len(v) for k,v in evaluation.items()}}
    return training,evaluation,manifest

def metrics(text,row):
    if row["task"]=="selection":
        return {"exact":text.strip().upper()==row["chosen"]}
    # Lexical overlap is a reproduction proxy, not a semantic correctness score.
    predicted=terms(text);expected=terms(row["chosen"])
    overlap=len(predicted & expected)
    return {"exact":text.strip().casefold()==row["chosen"].strip().casefold(),
            "lexical_f1":2*overlap/(len(predicted)+len(expected)) if predicted or expected else 0.0}

async def evaluate_set(model,rows):
    records=[]
    for row in rows:
        try:
            result=await model.generate(ModelRequest(row["prompt"],8 if row["task"]=="selection" else 64))
            output=result.text;completed=True
        except ProviderError:
            output="";completed=False
        records.append({"id":row["id"],"concept":row["concept"],"expected":row["chosen"],
                        "output":output,"completed":completed,**metrics(output,row)})
    summary={"total":len(records),"completed":sum(r["completed"] for r in records),
             "exact":sum(r["exact"] for r in records),"records":records}
    if rows[0]["task"]=="recall":
        summary["mean_lexical_f1"]=sum(r["lexical_f1"] for r in records)/len(records)
    else:
        counts=Counter(r["concept"] for r in records if r["exact"])
        summary["both_orders_correct"]=sum(n==2 for n in counts.values())
    return summary

def quality(before,after):
    checks={}
    for name,b in before.items():
        a=after[name]
        checks[name+"_complete"]=b["total"]==b["completed"]==a["total"]==a["completed"]
        checks[name+"_paired"]= [r["id"] for r in b["records"]]==[r["id"] for r in a["records"]]
        if name.endswith("_selection"):
            checks[name+"_no_regression"]=all(not x["exact"] or y["exact"] for x,y in zip(b["records"],a["records"]))
            checks[name+"_both_orders_threshold"]=a["both_orders_correct"]>=21
            checks[name+"_gain"]=a["both_orders_correct"]>b["both_orders_correct"]
    checks["learned_recall_gain"]=after["learned_recall"]["mean_lexical_f1"]>before["learned_recall"]["mean_lexical_f1"]
    checks["unseen_recall_no_regression"]=after["unseen_recall"]["mean_lexical_f1"]>=before["unseen_recall"]["mean_lexical_f1"]
    return {"checks":checks,"experimental_gate_passed":all(checks.values()),
            "scientific_correctness_validated":False,"external_quality_gate_passed":False,
            "automatic_promotion":False}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-download",action="store_true")
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    if not args.allow_download:parser.error("Explicit download required")
    from .sapiens_cpu import CPUModel
    from safetensors.torch import save_file
    rows,sets,manifest=build_data()
    args.output.mkdir(parents=True,exist_ok=True)
    (args.output/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    cpu=CPUModel(MODEL,REVISION,True)
    # Fail before baseline generation if any example exceeds the actual tokenizer budget.
    for row in rows:
        encode(cpu.tokenizer,row)
    print(f'Preflight passed: {len(rows)} encoded training examples',flush=True)
    before={k:asyncio.run(evaluate_set(cpu,v)) for k,v in sets.items()}
    (args.output/"baseline.json").write_text(json.dumps(before,ensure_ascii=False,indent=2),encoding="utf-8")
    print('Baseline saved; starting optimizer steps',flush=True)
    adapters,training=train(cpu,rows,lr=0.0003)
    if training['optimizer_steps']!=98 or training['learning_rate']!=0.0003:
        raise RuntimeError('Unexpected training configuration')
    print('Adapter training finished; starting paired evaluation',flush=True)
    # Persist experimental weights even if the later diagnostic times out.
    save_file({n:p.detach().cpu().contiguous() for n,p in adapters.items()},
              str(args.output/"unqualified_knowledge_adapter.safetensors"),
              metadata={"model":MODEL,"revision":REVISION,"rank":str(RANK),"alpha":str(ALPHA)})
    (args.output/"training.json").write_text(json.dumps(training,indent=2),encoding="utf-8")
    after={k:asyncio.run(evaluate_set(cpu,v)) for k,v in sets.items()}
    result=quality(before,after)
    report={"model":MODEL,"revision":REVISION,"manifest":manifest,"training":training,
            "before":before,"after":after,"quality":result,"training_performed":True,
            "scope":"synthetic editorial document selection and lexical recall; no external evaluation",
            "production_eligible":False}
    (args.output/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({"training":{k:v for k,v in training.items() if k!="losses"},
                      "before":{k:{n:v for n,v in r.items() if n!="records"} for k,r in before.items()},
                      "after":{k:{n:v for n,v in r.items() if n!="records"} for k,r in after.items()},
                      "quality":result},indent=2))
    return 0 if result["experimental_gate_passed"] else 1

if __name__=="__main__":
    raise SystemExit(main())
