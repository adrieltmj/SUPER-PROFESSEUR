"""Bounded CPU LoRA pilot on the original curriculum. Never promotes a model."""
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
            self.a=nn.Parameter(torch.empty(RANK,base.in_features))
            self.b=nn.Parameter(torch.zeros(base.out_features,RANK))
            nn.init.kaiming_uniform_(self.a,a=5**0.5)
        def forward(self,x):
            return self.base(x)+(x @ self.a.T @ self.b.T)*(ALPHA/RANK)
    for p in model.parameters():p.requires_grad_(False)
    targets=[(name,module) for name,module in model.named_modules()
             if name.rsplit(".",1)[-1] in ("q_proj","v_proj") and isinstance(module,nn.Linear)]
    if not 1<=len(targets)<=100:raise ValueError("Unexpected attention layout")
    for name,module in targets:
        parent,leaf=name.rsplit(".",1)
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

def completion_logprob(torch,logits,labels):
    """Mean teacher-forced completion log probability; ignore prompt/padding."""
    targets=labels[:,1:]
    mask=targets.ne(-100)
    if not mask.any(dim=1).all():raise ValueError("Missing completion labels")
    safe=targets.masked_fill(~mask,0)
    values=torch.nn.functional.log_softmax(logits[:,:-1,:],dim=-1).gather(-1,safe.unsqueeze(-1)).squeeze(-1)
    return (values*mask).sum(dim=1)/mask.sum(dim=1)

def train(cpu,rows,*,epochs=1,lr=LR,initial=None,contrastive=False):
    if type(epochs) is not int or not 1<=epochs<=3 or not 0<lr<=0.001 or not 1<=len(rows)<=512:
        raise ValueError('Training budget exceeded')
    torch=cpu.torch
    torch.manual_seed(SEED)
    model=cpu.model
    adapters=attach(model,torch) if initial is None else initial
    frozen={n:p for n,p in model.named_parameters() if not p.requires_grad}
    base_before=tensor_digest(frozen);before=tensor_digest(adapters)
    optimizer=torch.optim.AdamW(list(adapters.values()),lr=lr)
    encoded=[encode(cpu.tokenizer,r) for r in rows]
    negatives={i:encode(cpu.tokenizer,{**r,"chosen":r["rejected"]}) for i,r in enumerate(rows) if contrastive and r.get("rejected") and r["rejected"]!=r["chosen"]}
    preference_steps=0
    order=[]
    for epoch in range(epochs):
        part=list(range(len(encoded)));random.Random(SEED+epoch).shuffle(part)
        order.extend(part)
    pad=cpu.tokenizer.pad_token_id
    if pad is None:pad=cpu.tokenizer.eos_token_id
    losses=[]
    model.train()
    try:
        for start in range(0,len(order),BATCH):
            indices=order[start:start+BATCH]
            batch=[encoded[i] for i in indices]
            length=max(len(x) for x,_ in batch)
            inputs=torch.tensor([x+[pad]*(length-len(x)) for x,_ in batch])
            labels=torch.tensor([y+[-100]*(length-len(y)) for _,y in batch])
            attention=torch.tensor([[1]*len(x)+[0]*(length-len(x)) for x,_ in batch])
            optimizer.zero_grad(set_to_none=True)
            result=model(input_ids=inputs,attention_mask=attention,labels=labels,use_cache=False)
            loss=result.loss
            selected=[(j,negatives[i]) for j,i in enumerate(indices) if i in negatives]
            if selected:
                rejected=[x for _,x in selected]
                n=max(len(x) for x,_ in rejected)
                ni=torch.tensor([x+[pad]*(n-len(x)) for x,_ in rejected])
                nl=torch.tensor([y+[-100]*(n-len(y)) for _,y in rejected])
                na=torch.tensor([[1]*len(x)+[0]*(n-len(x)) for x,_ in rejected])
                wrong=model(input_ids=ni,attention_mask=na,use_cache=False).logits
                good=completion_logprob(torch,result.logits,labels)[[j for j,_ in selected]]
                bad=completion_logprob(torch,wrong,nl)
                loss=loss+0.2*torch.nn.functional.softplus(0.5-good+bad).mean()
                preference_steps+=1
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
                     "weights_changed":True,"base_unchanged":True,"losses":losses,
                     "contrastive_examples":len(negatives),"contrastive_steps":preference_steps}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-download",action="store_true")
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    if not args.allow_download:parser.error("Explicit model download permission required")
    splits=generate();manifest=validate(splits)
    if manifest["corpus_sha256"]!=CORPUS:raise ValueError("Pinned corpus mismatch")
    from .sapiens_cpu import CPUModel
    from safetensors.torch import save_file
    cpu=CPUModel(MODEL,REVISION,True)
    before={k:asyncio.run(evaluate(cpu,splits[k])) for k in ("validation","transfer")}
    adapters,training=train(cpu,splits["train"])
    after={k:asyncio.run(evaluate(cpu,splits[k])) for k in ("validation","transfer")}
    quality=compare(before,after)
    args.output.mkdir(parents=True,exist_ok=True)
    save_file({n:p.detach().cpu().contiguous() for n,p in adapters.items()},
              str(args.output/"experimental_adapter.safetensors"),
              metadata={"model":MODEL,"revision":REVISION,"rank":str(RANK),"alpha":str(ALPHA)})
    report={"model":MODEL,"revision":REVISION,"corpus_sha256":CORPUS,"training":training,
            "before":before,"after":after,"quality":quality,"training_performed":True,
            "scope":"small synthetic pilot; no external benchmark or independent semantic review"}
    (args.output/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps({"training":{k:v for k,v in training.items() if k!="losses"},
                      "before":{k:{n:v for n,v in r.items() if n!="records"} for k,r in before.items()},
                      "after":{k:{n:v for n,v in r.items() if n!="records"} for k,r in after.items()},
                      "quality":quality},indent=2))
    return 0 if quality["pilot_quality_passed"] else 1

if __name__=="__main__":raise SystemExit(main())
