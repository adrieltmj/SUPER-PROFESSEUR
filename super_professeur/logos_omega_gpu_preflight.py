"""Offline 7B pilot preflight. Never loads weights, trains or provisions a GPU."""
import argparse
import json
from pathlib import Path
from .logos_omega_gpu_review import read,prepare
from .logos_omega_gpu_diagnostic import MODEL,REVISION
from .logos_omega_data import protected_keys,recompute
from .logos_omega_foundation import digest,parse
from .logos_omega_rescore import tolerant
from .sapiens_training import encode
from .logos_omega_gpu_balanced import select_recipe,recipe_config,RECIPE,RECIPE_V3

def preflight(records,report,tokenizer,*,recipe="original-v1"):
    proposal=prepare(records,report)
    config=recipe_config(recipe)
    selection=select_recipe(recipe,proposal["selection"])
    rows=selection["rows"]
    if len(rows)!=(144 if recipe==RECIPE_V3 else 72) or digest(rows)!=selection["curriculum_sha256"]:
        raise ValueError("Unexpected curriculum")
    excluded=protected_keys()
    stats=[];strict=relaxed=0
    for row in rows:
        if row["split"]!="train" or row["canonical_problem_id"] in excluded:
            raise ValueError("Protected problem in curriculum")
        target=parse(recompute(row),row["topic"])
        if target is None:
            raise ValueError("Invalid reference answer")
        strict+=parse(row["chosen"],row["topic"])==target
        relaxed+=tolerant(row["chosen"],row["topic"])==target
        ids,labels=encode(tokenizer,row)
        if len(ids)!=len(labels) or not 1<=len(ids)<=512:
            raise ValueError("Invalid tokenized example")
        supervised=sum(v!=-100 for v in labels)
        if not 0<supervised<len(ids) or labels[-1]!=tokenizer.eos_token_id:
            raise ValueError("Invalid supervision mask")
        stats.append({"id":row["id"],"tokens":len(ids),"supervised_tokens":supervised})
    total=sum(r["tokens"] for r in stats)
    if total>32768:raise ValueError("Pilot token budget exceeded")
    return {"model":MODEL,"revision":REVISION,"curriculum_sha256":selection["curriculum_sha256"],
            "examples":len(rows),"recipe":recipe,"kl_weight":config.get("kl_weight",0.0),"rank":config["rank"],"alpha":2*config["rank"],"epochs":config["epochs"],"learning_rate":config["learning_rate"],
            "proposed_microbatch":1,"optimizer_steps_if_no_accumulation":len(rows),
            "input_tokens":total,"supervised_tokens":sum(r["supervised_tokens"] for r in stats),
            "max_sequence_tokens":max(r["tokens"] for r in stats),
            "reference_completion_strict_correct":strict,"reference_completion_tolerant_correct":relaxed,
            "examples_tokenized":stats,"original_gate_passed":proposal["review"]["original_gate_passed"],
            "requires_owner_admission":True,"requires_cuda_training_smoke_test":True,
            "ready_to_train":False,"training_performed":False,"automatic_promotion":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--predictions",type=Path,required=True)
    p.add_argument("--report",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--recipe",choices=("original-v1",RECIPE,RECIPE_V3),default="original-v1")
    a=p.parse_args()
    raw,rsha=read(a.predictions);rep,psha=read(a.report)
    from transformers import AutoTokenizer
    t=AutoTokenizer.from_pretrained(MODEL,revision=REVISION,local_files_only=True,trust_remote_code=False,token=False)
    result=preflight([json.loads(l) for l in raw.splitlines() if l.strip()],json.loads(rep),t,recipe=a.recipe)
    result["source_sha256"]={"predictions":rsha,"report":psha}
    with a.output.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2)
    print(json.dumps({k:v for k,v in result.items() if k!="examples_tokenized"},indent=2))

if __name__=="__main__":main()
