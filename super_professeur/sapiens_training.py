"""Bounded CPU/CUDA LoRA pilot on the original curriculum. Never promotes a model."""
import argparse
import asyncio
import hashlib
import json
import random
from pathlib import Path
from .sapiens_curriculum import generate,validate
from .sapiens_indexed import inspect
from .sapiens import ReasoningError
from .contracts import ModelRequest
from .providers import ProviderError

MODEL="HuggingFaceTB/SmolLM2-135M-Instruct"
REVISION="12fd25f77366fa6b3b4b768ec3050bf629380bac"
CORPUS="e0a300511fafa275c69c6e5c820f5e204bea43fa6c1736c91c2f18ee19fecf29"
SEED=20261222
RANK=8
ALPHA=16
BATCH=4
MAX_LENGTH=512
LR=0.001
OUTPUT_TOKENS=32

def encode(tokenizer,row):
    prefix=tokenizer.apply_chat_template([{"role":"user","content":row["prompt"]}],
                                         tokenize=True,add_generation_prompt=True)
    completion=tokenizer.encode(row["chosen"],add_special_tokens=False)
    if not completion or tokenizer.eos_token_id is None:raise ValueError("Missing completion or EOS")
    tail=completion+[tokenizer.eos_token_id]
    if len(prefix)+len(tail)>MAX_LENGTH:raise ValueError("Example exceeds token budget")
    return list(prefix)+tail,[-100]*len(prefix)+tail

def score(text,row):
    try:r=inspect(text,row["question"])
    except (ReasoningError,ValueError,TypeError,RecursionError):r={"status":"invalid"}
    return {"candidate":r["status"]=="candidate",
            "correct":r["status"]=="candidate" and r["answer"]==row["expected"],
            "exact_expression":isinstance(text,str) and text.strip()==row["chosen"]}

async def evaluate(model,rows):
    records=[]
    for row in rows:
        try:
            response=await model.generate(ModelRequest(row["prompt"],OUTPUT_TOKENS))
            text=response.text;completed=True
        except ProviderError:text="";completed=False
        records.append({"id":row["id"],"family":row["family"],"language":row["language"],
                        "completed":completed,"output":text,**score(text,row)})
    return {"total":len(records),"correct":sum(r["correct"] for r in records),
            "candidates":sum(r["candidate"] for r in records),
            "exact_expressions":sum(r["exact_expression"] for r in records),
            "completed":sum(r["completed"] for r in records),"records":records}

def compare(before,after):
    checks={}
    for name in ("validation","transfer"):
        b,a=before[name],after[name]
        expected=48
        checks[name+"_complete"]=b["total"]==a["total"]==b["completed"]==a["completed"]==expected
        checks[name+"_same_cases"]=[r["id"] for r in b["records"]]==[r["id"] for r in a["records"]]
        checks[name+"_no_regression"]=all(not x["correct"] or y["correct"] for x,y in zip(b["records"],a["records"]))
    checks["validation_gain"]=after["validation"]["correct"]>before["validation"]["correct"]
    checks["transfer_gain"]=after["transfer"]["correct"]>before["transfer"]["correct"]
    checks["validation_at_least_36"]=after["validation"]["correct"]>=36
    checks["transfer_at_least_36"]=after["transfer"]["correct"]>=36
    return {"checks":checks,"pilot_quality_passed":all(checks.values()),
            "external_quality_gate_passed":False,"automatic_promotion":False}

def attach(model,torch):
    from torch import nn
    class Adapter(nn.Module):
        def __init__(self,base):
            super().__init__()
            self.base=base
            self.a=nn.Parameter(torch.empty(RANK,base.in_features,device=base.weight.device,dtype=base.weight.dtype))
            self.b=nn.Parameter(torch.zeros(base.out_features,RANK,device=base.weight.device,dtype=base.weight.dtype))
            nn.init.kaiming_uniform_(self.a,a=5**0.5)
        def forward(self,x):
            return self.base(x)+(x @ self.a.T @ self.b.T)*(ALPHA/RANK)
    for p in model.parameters():p.requires_grad_(False)
    targets=[(name,module) for name,module in model.named_modules()
             if name.rsplit(".",1)[-1] in ("q_proj","v_proj") and isinstance(module,nn.Linear)]
    if not 1<=len(targets)<=100:raise ValueError("Unexpected attention layout")
    for name,module in targets:
        parent,_,leaf=name.rpartition(".")
        setattr(model.get_submodule(parent),leaf,Adapter(module))
    adapters={name:p for name,p in model.named_parameters() if p.requires_grad}
    if not adapters or any(not name.endswith((".a",".b")) for name in adapters):
        raise ValueError("Unexpected trainable parameter")
    return adapters

def tensor_digest(parameters):
    h=hashlib.sha256()
    for name,p in sorted(parameters.items()):
        h.update(name.encode()+b"\0")
        h.update(str(tuple(p.shape)).encode()+b"\0")
        h.update(p.detach().cpu().contiguous().numpy().tobytes())
    return h.hexdigest()

def train(cpu,rows,*,epochs=1,lr=LR,resume=None):
    if type(epochs) is not int or not 1<=epochs<=4:
        raise ValueError("Invalid epoch count")
    if type(lr) not in (int,float) or not 0.00001<=lr<=0.002:
        raise ValueError("Invalid learning rate")
    if not 1<=len(rows)<=192:
        raise ValueError("Invalid training size")
    torch=cpu.torch
    torch.manual_seed(SEED)
    model=cpu.model
    device=next(model.parameters()).device
    if resume is None:
        adapters=attach(model,torch)
    else:
        if set(resume)!={"adapter_sha256","base_sha256"}:
            raise ValueError("Expected verified adapter and base digests")
        adapters={n:p for n,p in model.named_parameters() if p.requires_grad}
        if not adapters or any(not n.endswith((".a",".b")) for n in adapters):
            raise ValueError("Restored adapters required")
    frozen={n:p for n,p in model.named_parameters() if not p.requires_grad}
    base_before=tensor_digest(frozen);before=tensor_digest(adapters)
    if resume is not None and (before!=resume["adapter_sha256"] or base_before!=resume["base_sha256"]):
        raise ValueError("Resume digest mismatch")
    optimizer=torch.optim.AdamW(list(adapters.values()),lr=lr)
    encoded=[encode(cpu.tokenizer,r) for r in rows]
    rng=random.Random(SEED)
    orders=[]
    for _ in range(epochs):
        order=list(range(len(encoded)))
        rng.shuffle(order)
        orders.append(order)
    pad=cpu.tokenizer.pad_token_id
    if pad is None:pad=cpu.tokenizer.eos_token_id
    losses=[]
    model.train()
    try:
        for order in orders:
            for start in range(0,len(order),BATCH):
                batch=[encoded[i] for i in order[start:start+BATCH]]
                length=max(len(x) for x,_ in batch)
                inputs=torch.tensor([x+[pad]*(length-len(x)) for x,_ in batch],device=device)
                labels=torch.tensor([y+[-100]*(length-len(y)) for _,y in batch],device=device)
                attention=torch.tensor([[1]*len(x)+[0]*(length-len(x)) for x,_ in batch],device=device)
                optimizer.zero_grad(set_to_none=True)
                loss=model(input_ids=inputs,attention_mask=attention,labels=labels,use_cache=False).loss
                if not torch.isfinite(loss):raise RuntimeError("Nonfinite training loss")
                loss.backward()
                torch.nn.utils.clip_grad_norm_(list(adapters.values()),1.0,error_if_nonfinite=True)
                optimizer.step()
                losses.append(float(loss.detach()))
    finally:model.eval()
    after=tensor_digest(adapters)
    base_after=tensor_digest(frozen)
    if before==after or base_before!=base_after:raise RuntimeError("Parameter integrity check failed")
    return adapters,{"optimizer_steps":len(losses),"examples":len(rows),"epochs":epochs,"learning_rate":lr,
                     "trainable_parameters":sum(p.numel() for p in adapters.values()),
                     "frozen_parameters":sum(p.numel() for p in frozen.values()),
                     "adapter_before_sha256":before,"adapter_after_sha256":after,
                     "base_before_sha256":base_before,"base_after_sha256":base_after,
                     "weights_changed":True,"base_unchanged":True,"losses":losses}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-download",action="store_true")
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--device",choices=("cpu","cuda"),default="cpu")
    args=parser.parse_args()
    if not args.allow_download:parser.error("Explicit model download permission required")
    splits=generate();manifest=validate(splits)
    if manifest["corpus_sha256"]!=CORPUS:raise ValueError("Pinned corpus mismatch")
    from .sapiens_cpu import CPUModel
    from safetensors.torch import save_file
    cpu=CPUModel(MODEL,REVISION,True,device=args.device)
    before={k:asyncio.run(evaluate(cpu,splits[k])) for k in ("validation","transfer")}
    adapters,training=train(cpu,splits["train"])
    args.output.mkdir(parents=True,exist_ok=True)
    # Save the unapproved adapter before potentially expensive evaluation.
    tmp=args.output/"experimental_adapter.tmp"
    save_file({n:p.detach().cpu().contiguous() for n,p in adapters.items()},
              str(tmp),
              metadata={"model":MODEL,"revision":REVISION,"rank":str(RANK),"alpha":str(ALPHA)})
    tmp.replace(args.output/"experimental_adapter.safetensors")
    pending=args.output/"training_pending_evaluation.json"
    pending.write_text(json.dumps({"model":MODEL,"revision":REVISION,"training":training,
                                  "automatic_promotion":False,"device":args.device},indent=2),encoding="utf-8")
    after={k:asyncio.run(evaluate(cpu,splits[k])) for k in ("validation","transfer")}
    quality=compare(before,after)
    report={"model":MODEL,"revision":REVISION,"corpus_sha256":CORPUS,"training":training,
            "before":before,"after":after,"quality":quality,"training_performed":True,"device":args.device,
            "scope":"small synthetic pilot; no external benchmark or independent semantic review"}
    tmp_report=args.output/"report.json.tmp"
    tmp_report.write_text(json.dumps(report,indent=2),encoding="utf-8")
    tmp_report.replace(args.output/"report.json")
    pending.unlink()
    print(json.dumps({"training":{k:v for k,v in training.items() if k!="losses"},
                      "before":{k:{n:v for n,v in r.items() if n!="records"} for k,r in before.items()},
                      "after":{k:{n:v for n,v in r.items() if n!="records"} for k,r in after.items()},
                      "quality":quality},indent=2))
    return 0 if quality["pilot_quality_passed"] else 1

if __name__=="__main__":raise SystemExit(main())
