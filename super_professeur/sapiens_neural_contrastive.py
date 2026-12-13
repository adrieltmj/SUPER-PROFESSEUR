"""Fresh-base paired contrastive CPU LoRA experiment. Never promotes weights."""
import argparse
import gc
import json
import random
from pathlib import Path
from .knowledge import SEEDS,terms
from .sapiens_neural_curriculum import build_data
from .sapiens_training import MODEL,REVISION,RANK,ALPHA,attach,tensor_digest,SEED
from .sapiens_knowledge_diagnostic import summarize,label_margin
from .knowledge_semantic_pilot import Encoder,MODEL as DENSE_MODEL,REVISION as DENSE_REVISION

LR=0.0003
PAIR_BATCH=2
CONSISTENCY=0.05
EXPECTED_TRAIN="6735927339121fe65553b345dd89889c9e248b4582479efdd2c543f841649d80"
EVAL_PARTS=("validation","test","additional_holdout")

def label_ids(tokenizer):
    ids=[tokenizer.encode(x,add_special_tokens=False) for x in ("A","B")]
    if any(len(x)!=1 for x in ids) or ids[0]==ids[1]:
        raise ValueError("Expected distinct single-token labels")
    return [x[0] for x in ids]

def preflight(tokenizer,rows):
    label_ids(tokenizer)
    encoded=[]
    for row in rows:
        prefix=tokenizer.apply_chat_template([{"role":"user","content":row["prompt"]}],tokenize=True,add_generation_prompt=True)
        if not 1<=len(prefix)<=512:
            raise ValueError("Actual tokenizer exceeds 512-token budget")
        encoded.append(list(prefix))
    return encoded

def paired_loss(logits,torch):
    # Row order is A-correct, B-correct, repeated for intact pairs.
    if logits.ndim!=2 or logits.shape[1]!=2 or not 2<=len(logits)<=2*PAIR_BATCH or len(logits)%2:
        raise ValueError("Invalid intact-pair batch")
    if not torch.isfinite(logits).all():
        raise RuntimeError("Nonfinite logits")
    target=torch.tensor([0,1]*(len(logits)//2),device=logits.device)
    ce=torch.nn.functional.cross_entropy(logits,target)
    margins=logits[:,0]-logits[:,1]
    # Penalize the position-dependent common offset, not the content contrast.
    penalty=(margins.reshape(-1,2).mean(dim=1)**2).mean()
    return ce+CONSISTENCY*penalty

def train_paired(cpu,rows,encoded):
    if len(rows)!=338 or len(encoded)!=len(rows):
        raise ValueError("Unexpected training size")
    for a,b in zip(rows[::2],rows[1::2]):
        if a["pair_id"]!=b["pair_id"] or (a["chosen"],b["chosen"])!=("A","B") or a["document_ids"]!=b["document_ids"][::-1]:
            raise ValueError("Invalid training pair")
    torch=cpu.torch
    torch.manual_seed(SEED)
    model=cpu.model
    adapters=attach(model,torch)
    frozen={n:p for n,p in model.named_parameters() if not p.requires_grad}
    base_before=tensor_digest(frozen);before=tensor_digest(adapters)
    optimizer=torch.optim.AdamW(list(adapters.values()),lr=LR)
    ids=label_ids(cpu.tokenizer)
    pad=cpu.tokenizer.pad_token_id
    if pad is None:pad=cpu.tokenizer.eos_token_id
    if pad is None:raise ValueError("Missing padding token")
    order=list(range(len(rows)//2));random.Random(SEED).shuffle(order)
    losses=[]
    model.train()
    try:
        for start in range(0,len(order),PAIR_BATCH):
            batch=[encoded[2*i+j] for i in order[start:start+PAIR_BATCH] for j in (0,1)]
            length=max(map(len,batch))
            inputs=torch.tensor([x+[pad]*(length-len(x)) for x in batch])
            mask=torch.tensor([[1]*len(x)+[0]*(length-len(x)) for x in batch])
            last=torch.tensor([len(x)-1 for x in batch])
            optimizer.zero_grad(set_to_none=True)
            logits=model(input_ids=inputs,attention_mask=mask,use_cache=False).logits
            selected=logits[torch.arange(len(batch)),last][:,ids].float()
            loss=paired_loss(selected,torch)
            if not torch.isfinite(loss):raise RuntimeError("Nonfinite loss")
            loss.backward()
            torch.nn.utils.clip_grad_norm_(list(adapters.values()),1.0,error_if_nonfinite=True)
            optimizer.step()
            losses.append(float(loss.detach()))
    finally:model.eval()
    after=tensor_digest(adapters);base_after=tensor_digest(frozen)
    if before==after or base_before!=base_after or len(losses)!=85:
        raise RuntimeError("Optimizer or parameter integrity failure")
    return adapters,{"optimizer_steps":len(losses),"examples":len(rows),"pairs":len(rows)//2,
                     "learning_rate":LR,"consistency_weight":CONSISTENCY,"epochs":1,
                     "trainable_parameters":sum(p.numel() for p in adapters.values()),
                     "frozen_parameters":sum(p.numel() for p in frozen.values()),
                     "adapter_before_sha256":before,"adapter_after_sha256":after,
                     "base_before_sha256":base_before,"base_after_sha256":base_after,
                     "weights_changed":True,"base_unchanged":True,"losses":losses}

def lexical_margin(row,docs):
    q=terms(docs[row["concept"]].title)
    a,b=(terms(docs[i].body) for i in row["document_ids"])
    return (len(q&a)-len(q&b))/max(1,len(q))

def dense_margins(encoder,docs,rows):
    ordered=sorted(docs)
    index={ident:i for i,ident in enumerate(ordered)}
    passages=encoder.encode([docs[i].body for i in ordered],"passage: ")
    queries=encoder.encode([docs[i].title for i in ordered],"query: ")
    scores=(queries@passages.T).tolist()
    return {r["id"]:scores[index[r["concept"]]][index[r["document_ids"][0]]]-scores[index[r["concept"]]][index[r["document_ids"][1]]]
            for r in rows}

def quality(results):
    checks={}
    for part in EVAL_PARTS:
        base=results["base"][part];after=results["adapter"][part]
        lex=results["lexical"][part];dense=results["dense"][part]
        for name,s in (("base",base),("adapter",after),("lexical",lex),("dense",dense)):
            checks[part+"_"+name+"_complete"]=s["pairs"]==len(s["records"])==27
            checks[part+"_"+name+"_paired"]=[r["concept"] for r in s["records"]]==[r["concept"] for r in base["records"]]
        checks[part+"_raw_threshold"]=after["raw_both_correct"]>=21
        checks[part+"_raw_gain"]=after["raw_both_correct"]>base["raw_both_correct"]
        checks[part+"_raw_no_regression"]=all(not x["raw_both_correct"] or y["raw_both_correct"] for x,y in zip(base["records"],after["records"]))
        checks[part+"_sym_no_regression"]=all(not x["symmetrized_correct"] or y["symmetrized_correct"] for x,y in zip(base["records"],after["records"]))
        checks[part+"_at_least_retrieval_baselines"]=after["raw_both_correct"]>=max(lex["raw_both_correct"],dense["raw_both_correct"])
    return {"checks":checks,"experimental_gate_passed":all(checks.values()),"external_quality_gate_passed":False,
            "scientific_correctness_validated":False,"automatic_promotion":False}

def write(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf-8")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--allow-download",action="store_true")
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    if not args.allow_download:p.error("Explicit download required")
    from .sapiens_cpu import CPUModel
    from safetensors.torch import save_file
    rows,manifest=build_data()
    if manifest["row_sha256"]["train"]!=EXPECTED_TRAIN:raise ValueError("Pinned curriculum mismatch")
    args.output.mkdir(parents=True,exist_ok=False)
    write(args.output/"manifest.json",manifest)
    docs={d.id:d for d in SEEDS}
    evaluation={k:rows[k] for k in EVAL_PARTS}
    cpu=CPUModel(MODEL,REVISION,True)
    encoded={k:preflight(cpu.tokenizer,v) for k,v in rows.items()}
    print("Tokenizer preflight passed: 500 examples",flush=True)
    results={"lexical":{k:summarize(v,lambda r:lexical_margin(r,docs),margin=0) for k,v in evaluation.items()},
             "base":{k:summarize(v,lambda r:label_margin(cpu,r)) for k,v in evaluation.items()}}
    write(args.output/"baseline.json",results)
    adapters,training=train_paired(cpu,rows["train"],encoded["train"])
    save_file({n:p.detach().cpu().contiguous() for n,p in adapters.items()},
              str(args.output/"unqualified_contrastive_adapter.safetensors"),
              metadata={"model":MODEL,"revision":REVISION,"rank":str(RANK),"alpha":str(ALPHA),"experiment":"paired-contrastive-v1"})
    write(args.output/"training.json",training)
    print("85 paired optimizer steps complete; adapter saved",flush=True)
    results["adapter"]={k:summarize(v,lambda r:label_margin(cpu,r)) for k,v in evaluation.items()}
    write(args.output/"partial_evaluation.json",results)
    del adapters,cpu
    gc.collect()
    encoder=Encoder(True)
    dense=dense_margins(encoder,docs,[r for v in evaluation.values() for r in v])
    results["dense"]={k:summarize(v,lambda r:dense[r["id"]],margin=0.000001) for k,v in evaluation.items()}
    gate=quality(results)
    report={"model":MODEL,"revision":REVISION,"dense_model":DENSE_MODEL,"dense_revision":DENSE_REVISION,
            "manifest":manifest,"training":training,"results":results,"quality":gate,
            "training_performed":True,"production_eligible":False,"independent_validation":False,
            "scope":"internal paired reference-selection; not free-text scientific correctness"}
    write(args.output/"report.json",report)
    print(json.dumps({"training":{k:v for k,v in training.items() if k!="losses"},
                      "results":{n:{k:{x:y for x,y in s.items() if x!="records"} for k,s in v.items()} for n,v in results.items()},
                      "quality":gate},indent=2))
    return 0 if gate["experimental_gate_passed"] else 1

if __name__=="__main__":raise SystemExit(main())
