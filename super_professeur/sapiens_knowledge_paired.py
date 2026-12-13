"""V2: paired-order supervision and harder same-domain distractors.

Reuses V1 evaluation as a development diagnostic, NOT a fresh external test.
Trains a new adapter on the original pinned base; never promotes a checkpoint.
"""
import argparse
import asyncio
from collections import defaultdict, Counter
import hashlib
import json
from pathlib import Path
from .knowledge import terms
from .sapiens_knowledge_pilot import (
    build_data, split_documents, recall, select, digest, first_sentence,
    evaluate_set, quality, MODEL, REVISION, RANK, ALPHA, train, encode,
)

HISTORICAL_REPORT_SHA256="2ac30767e3b9e811aa41da6cdd0e43eb26ad9db0ff8c2e96a815dcbe7dde1c18"
EVALUATION_SHA256="aaa45afb16d2499cc0a79723fb79ec897302f0e1d2e8f9ee6e2e0045500f0233"

def paired_data():
    _,evaluation,manifest=build_data()
    if manifest["evaluation_sha256"]!=EVALUATION_SHA256:
        raise ValueError("V1 development evaluation changed")
    splits=split_documents()
    groups=defaultdict(list)
    for doc in splits["train"]:
        groups[doc.domain].append(doc)
    ordered=[sorted(group,key=lambda d:digest(["paired-v2",d.id]))
             for _,group in sorted(groups.items())]
    selected=[]
    # Round-robin across domains; every training concept keeps its recall example.
    for index in range(max(map(len,ordered))):
        for group in ordered:
            if index<len(group):
                selected.append(group[index])
    selected=selected[:158]
    rows=[recall(doc) for doc in splits["train"]]
    for doc in selected:
        choices=[d for d in groups[doc.domain] if d.id!=doc.id]
        if not choices:
            raise ValueError("No training distractor")
        query=terms(doc.title)
        # Harder negatives, chosen solely from training documents.
        distractor=min(choices,key=lambda d:(
            -len(query & terms(d.title)),
            -len(query & terms(first_sentence(d))),
            digest(["paired-v2",doc.id,d.id])))
        rows.extend([select(doc,distractor,False),select(doc,distractor,True)])
    heldout={d.id for split in ("validation","test") for d in splits[split]}
    if any(set(r["document_ids"]) & heldout for r in rows):
        raise ValueError("Held-out leakage")
    if len(rows)!=512 or len({r["id"] for r in rows})!=512:
        raise ValueError("Unexpected training budget")
    if {r["prompt"] for r in rows} & {r["prompt"] for g in evaluation.values() for r in g}:
        raise ValueError("Evaluation prompt leakage")
    return rows,evaluation,{**manifest,"training_sha256":digest(rows),
                            "training_examples":len(rows),"paired_concepts":len(selected),
                            "training_task_counts":dict(Counter(r["task"] for r in rows)),
                            "evaluation_scope":"reused_v1_development_diagnostic"}

def read_historical(path,manifest):
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=HISTORICAL_REPORT_SHA256:
        raise ValueError("Historical report hash mismatch")
    r=json.loads(raw)
    if (r["model"]!=MODEL or r["revision"]!=REVISION
        or r["manifest"]["evaluation_sha256"]!=manifest["evaluation_sha256"]
        or r["manifest"]["documents"]!=manifest["documents"]
        or not r["training_performed"] or r["quality"]["experimental_gate_passed"]):
        raise ValueError("Unexpected historical experiment")
    return r

def pair_correct(group):
    counts=Counter(x["concept"] for x in group["records"] if x["exact"])
    return {concept for concept,count in counts.items() if count==2}

def compare_v2(historical,after):
    result=quality(historical["before"],after)
    old=historical["after"]
    checks=result["checks"]
    for name in ("validation_selection","test_selection"):
        b,a=old[name],after[name]
        checks[name+"_v1_same_cases"]=[r["id"] for r in b["records"]]==[r["id"] for r in a["records"]]
        checks[name+"_v1_pair_gain"]=a["both_orders_correct"]>b["both_orders_correct"]
        checks[name+"_v1_pair_preservation"]=pair_correct(b)<=pair_correct(a)
        checks[name+"_v1_exact_no_regression"]=a["exact"]>=b["exact"]
    for name in ("learned_recall","unseen_recall"):
        checks[name+"_v1_no_regression"]=after[name]["mean_lexical_f1"]>=old[name]["mean_lexical_f1"]
    result["experimental_gate_passed"]=all(checks.values())
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--historical",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--allow-download",action="store_true")
    args=p.parse_args()
    if not args.allow_download:p.error("Explicit download permission required")
    from .sapiens_cpu import CPUModel
    from safetensors.torch import save_file
    rows,sets,manifest=paired_data()
    historical=read_historical(args.historical/"report.json",manifest)
    args.output.mkdir(parents=True,exist_ok=True)
    (args.output/"manifest.json").write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding="utf-8")
    cpu=CPUModel(MODEL,REVISION,True)
    for row in rows:encode(cpu.tokenizer,row)
    print("Preflight passed: 512 encoded training examples; 158 matched A/B pairs",flush=True)
    adapters,training=train(cpu,rows,lr=0.0003)
    if training["optimizer_steps"]!=128 or training["base_after_sha256"]!=historical["training"]["base_after_sha256"]:
        raise RuntimeError("Unexpected optimizer count or base checkpoint")
    save_file({n:p.detach().cpu().contiguous() for n,p in adapters.items()},
              str(args.output/"unqualified_knowledge_adapter.safetensors"),
              metadata={"model":MODEL,"revision":REVISION,"rank":str(RANK),"alpha":str(ALPHA)})
    (args.output/"training.json").write_text(json.dumps(training,indent=2),encoding="utf-8")
    print("128 optimizer steps complete; evaluating reused development cases",flush=True)
    after={name:asyncio.run(evaluate_set(cpu,group)) for name,group in sets.items()}
    result=compare_v2(historical,after)
    report={"model":MODEL,"revision":REVISION,"manifest":manifest,"training":training,
            "historical_report_sha256":HISTORICAL_REPORT_SHA256,"before":historical["before"],
            "v1_after":historical["after"],"after":after,"quality":result,"training_performed":True,
            "scope":"reused V1 development diagnostics; lexical recall proxy; no independent external evaluation",
            "production_eligible":False}
    (args.output/"report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
    print(json.dumps({"training":{k:v for k,v in training.items() if k!="losses"},
                      "v1_after":{k:{n:v for n,v in g.items() if n!="records"} for k,g in historical["after"].items()},
                      "after":{k:{n:v for n,v in g.items() if n!="records"} for k,g in after.items()},
                      "quality":result},indent=2))
    return 0 if result["experimental_gate_passed"] else 1

if __name__=="__main__":
    raise SystemExit(main())
