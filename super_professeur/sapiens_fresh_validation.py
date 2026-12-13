"""Freeze a new public test split and select the prompt using development evidence only."""
import argparse
import asyncio
import hashlib
import json
import random
import urllib.request
from pathlib import Path
from collections import Counter
from .sapiens_holdout import development_indices,holdout_indices,COUNT
from .sapiens_neural_profile import SYSTEM as BASE_SYSTEM,BUDGET
from .sapiens_paired_reasoning import SYSTEM as CANDIDATE_SYSTEM
from .sapiens_profile_audit import audit
from .sapiens_format_audit import boxed_number
from .sapiens_gsm8k import URL,SHA256,load,extract
from .sapiens_specialist_live import MODEL,REVISION
from .providers import ProviderError

SEED=20261220
MIN_CORRECT=18

def fresh_indices(size):
    excluded=set(development_indices(size))|set(holdout_indices(size))
    pool=[i for i in range(size) if i not in excluded]
    if len(pool)<COUNT:raise ValueError("Dataset too small")
    return sorted(random.Random(SEED).sample(pool,COUNT))

def prompt_selection(baseline,paired,rows):
    """Recompute both development scores, never trust a reported pass flag."""
    audit(baseline,rows)
    indices=development_indices(len(rows))
    records=paired["records"]
    if (paired["system_prompt"]!=CANDIDATE_SYSTEM or paired["budget"]!=BUDGET
        or paired["sample_size"]!=len(indices) or sorted(r["index"] for r in records)!=indices):
        raise ValueError("Unexpected paired experiment")
    old_map={r["index"]:r for r in baseline["records"]}
    old_correct=new_correct=gains=losses=completed=0
    for r in records:
        i=r["index"]
        expected=extract("#### "+rows[i]["answer"].rsplit("####",1)[1].strip())
        if expected is None or r["expected"]!=str(expected):raise ValueError("Reference mismatch")
        old=boxed_number(old_map[i]["generation"]["text"])
        g=r["generation"]
        if type(r["completed"]) is not bool:raise ValueError("Invalid completion flag")
        if r["completed"]:
            if g.get("provider")!=MODEL+"@"+REVISION or g.get("budget")!=BUDGET:
                raise ValueError("Unexpected generation profile")
            new=boxed_number(g["text"]);completed+=1
        else:
            if g:raise ValueError("Unexpected failed generation")
            new=None
        oc=old==expected;nc=new==expected
        if (r["old_correct"] is not oc or r["new_correct"] is not nc
            or r["old_answer"]!=(str(old) if old is not None else None)
            or r["new_answer"]!=(str(new) if new is not None else None)):
            raise ValueError("Paired score mismatch")
        old_correct+=int(oc);new_correct+=int(nc)
        gains+=int(nc and not oc);losses+=int(oc and not nc)
    improved=completed==len(indices) and new_correct>old_correct and losses==0
    if (paired["old_same_grader"]!=old_correct or paired["new_same_grader"]!=new_correct
        or paired["gains"]!=gains or paired["losses"]!=losses or paired["completed"]!=completed
        or paired["development_improvement"] is not improved):
        raise ValueError("Paired aggregate mismatch")
    return {"selected":"candidate" if improved else "baseline","old_correct":old_correct,
            "new_correct":new_correct,"gains":gains,"losses":losses,"completed":completed,
            "candidate_improvement":improved,"system_prompt":CANDIDATE_SYSTEM if improved else BASE_SYSTEM}

async def evaluate(model,rows,selection):
    system=selection["system_prompt"]
    if system not in (BASE_SYSTEM,CANDIDATE_SYSTEM):raise ValueError("Unknown profile")
    records=[]
    for i in fresh_indices(len(rows)):
        item=rows[i]
        expected=extract("#### "+item["answer"].rsplit("####",1)[1].strip())
        if expected is None:raise ValueError("Invalid reference")
        try:
            g=await model.generate_profile(item["question"],system,BUDGET)
            if g.get("provider")!=MODEL+"@"+REVISION or g.get("budget")!=BUDGET:
                raise ValueError("Unexpected profile")
            actual=boxed_number(g["text"])
            status="unparsed" if actual is None else "correct" if actual==expected else "wrong_answer"
        except ProviderError:
            g={};actual=None;status="provider_unavailable"
        records.append({"index":i,"expected":str(expected),"actual":str(actual) if actual is not None else None,
                        "status":status,"generation":g})
    correct=sum(r["status"]=="correct" for r in records)
    completed=sum(r["status"]!="provider_unavailable" for r in records)
    return {"dataset_sha256":SHA256,"seed":SEED,"sample_size":COUNT,"model":MODEL,"revision":REVISION,
            "budget":BUDGET,"selection":selection,
            "excluded_indices":sorted(set(development_indices(len(rows)))|set(holdout_indices(len(rows)))),
            "correct":correct,"completed":completed,"categories":dict(Counter(r["status"] for r in records)),
            "direct_threshold_met":correct>=MIN_CORRECT and completed==COUNT,
            "records":records,"combined_quality_gate_passed":False,"independent_review":False,
            "general_intelligence_certified":False,"training_contamination_ruled_out":False}

def read_report(path):
    if path.stat().st_size>1_000_000:raise ValueError("Report too large")
    return json.loads(path.read_text(encoding="utf-8"))

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--baseline",type=Path,required=True)
    p.add_argument("--paired",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--allow-download",action="store_true")
    args=p.parse_args()
    if not args.allow_download:p.error("Explicit download permission required")
    with urllib.request.urlopen(URL,timeout=30) as r:rows=load(r.read(1_000_001))
    selection=prompt_selection(read_report(args.baseline),read_report(args.paired),rows)
    print(json.dumps(selection,indent=2))
    from .sapiens_cpu import CPUModel
    result=asyncio.run(evaluate(CPUModel(MODEL,REVISION,True),rows,selection))
    result["grader_sha256"]=hashlib.sha256(Path(__file__).with_name("sapiens_format_audit.py").read_bytes()).hexdigest()
    args.output.write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k!="records"},indent=2))
    return 0 if result["direct_threshold_met"] else 1

if __name__=="__main__":raise SystemExit(main())
