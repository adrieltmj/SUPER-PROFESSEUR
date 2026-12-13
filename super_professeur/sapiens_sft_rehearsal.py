"""Preparation VI: completion-only SFT primitives and bounded restart rehearsal.

No downloader, model loader, training CLI or automatic workflow. The caller
must establish rights, resource authorization and verified local environment.
A tiny synthetic model may exercise these primitives, never certify Qwen 4B.
"""
from hashlib import sha256
import json
import math
from pathlib import Path
import random
from .genesis_certificates import checksum,unique_object,reject_constant
from .sapiens_foundation_candidate import candidate,MAX_SEQUENCE,MAX_GENERATION
from .sapiens_environment import digest_file,read_json
from .sapiens_scientific_curriculum import generate,validate

VERSION="sapiens-scientific-sft-rehearsal-v1"
SPEC=candidate()["pilot"]
SEED=SPEC["seed"]
RANK=SPEC["rank"]
ALPHA=SPEC["alpha"]
ACCUM=SPEC["gradient_accumulation"]
LR=float(SPEC["learning_rate"])
MAX_STEPS=2

def encode(tokenizer,row):
    if row.get("partition")!="train":raise ValueError("Only training rows can enter optimizer")
    content=json.dumps(row["completion"],ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)
    messages=[{"role":"user","content":row["prompt"]}]
    prefix=tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True)
    full=tokenizer.apply_chat_template(messages+[{"role":"assistant","content":content}],
                                      tokenize=True,add_generation_prompt=False)
    if not isinstance(prefix,list) or not isinstance(full,list) or any(type(t) is not int or t<0 for t in prefix+full):
        raise ValueError("Expected token ID lists")
    if not prefix or full[:len(prefix)]!=prefix:raise ValueError("Chat template prefix mismatch")
    tail=full[len(prefix):];eos=tokenizer.eos_token_id
    if type(eos) is not int or tail.count(eos)!=1 or tail.index(eos)==0:raise ValueError("Expected exactly one assistant EOS")
    tail=tail[:tail.index(eos)+1]
    if tokenizer.decode(tail[:-1],skip_special_tokens=False)!=content:
        raise ValueError("Assistant completion round-trip mismatch")
    ids=prefix+tail
    if len(ids)>MAX_SEQUENCE or len(tail)>MAX_GENERATION:raise ValueError("Token budget exceeded; no truncation")
    return ids,[-100]*len(prefix)+tail

def prepare(tokenizer,rows):
    manifest=validate(rows)
    encoded=[encode(tokenizer,r) for r in rows["train"]]
    lengths=[len(ids) for ids,_ in encoded]
    return encoded,{"corpus_manifest_sha256":manifest["sha256"],"encoded_sha256":checksum(encoded),
                    "training_rows":len(encoded),"minimum_tokens":min(lengths),"maximum_tokens":max(lengths),
                    "supervised_tokens":sum(sum(t!=-100 for t in labels) for _,labels in encoded),
                    "rights_approved":False,"training_authorized":False}

def batch_order(encoded,step):
    if type(step) is not int or not 0<=step<MAX_STEPS or len(encoded)<MAX_STEPS*ACCUM:
        raise ValueError("Rehearsal step outside budget")
    order=list(range(len(encoded)));random.Random(SEED).shuffle(order)
    return [encoded[i] for i in order[step*ACCUM:(step+1)*ACCUM]]

def tensor_digest(params):
    import torch
    h=sha256()
    for name,t in sorted(params.items()):
        h.update(json.dumps([name,str(t.dtype),list(t.shape)],separators=(",",":")).encode()+b"\0")
        raw=t.detach().cpu().contiguous().reshape(-1).view(torch.uint8)
        h.update(raw.numpy().tobytes())
    return h.hexdigest()

def partition(model):
    trainable={n:p for n,p in model.named_parameters() if p.requires_grad}
    frozen={n:p for n,p in model.named_parameters() if not p.requires_grad}
    if not trainable or not frozen or any(not n.endswith((".lora_a",".lora_b")) or str(p.dtype)!="torch.float32" for n,p in trainable.items()):
        raise ValueError("Unexpected trainable parameter set")
    return trainable,frozen

def attach(model,*,expected_projections=72):
    import torch
    from torch import nn
    if type(expected_projections) is not int or not 1<=expected_projections<=72:raise ValueError("Projection count outside bounds")
    if any(n.endswith((".lora_a",".lora_b")) for n,_ in model.named_parameters()):raise ValueError("Adapter already attached")
    targets=[(name,m) for name,m in model.named_modules() if name.rsplit(".",1)[-1] in ("q_proj","v_proj") and isinstance(m,nn.Linear)]
    if len(targets)!=expected_projections:raise ValueError("Unexpected q/v projection count")
    class Adapter(nn.Module):
        def __init__(self,base):
            super().__init__();self.base=base
            self.lora_a=nn.Parameter(torch.empty(RANK,base.in_features,device=base.weight.device,dtype=torch.float32))
            self.lora_b=nn.Parameter(torch.zeros(base.out_features,RANK,device=base.weight.device,dtype=torch.float32))
            nn.init.kaiming_uniform_(self.lora_a,a=math.sqrt(5))
        def forward(self,x):
            return self.base(x)+((x.float()@self.lora_a.T@self.lora_b.T)*(ALPHA/RANK)).to(x.dtype)
    torch.manual_seed(SEED)
    for p in model.parameters():p.requires_grad_(False)
    for name,m in targets:
        parent,_,leaf=name.rpartition(".");setattr(model.get_submodule(parent),leaf,Adapter(m))
    return partition(model)[0]

def optimizer_for(model):
    import torch
    trainable,_=partition(model)
    return torch.optim.AdamW(list(trainable.values()),lr=LR,betas=(0.9,0.999),eps=1e-8,weight_decay=0.0,foreach=False,fused=False)

def check_optimizer(model,optimizer):
    import torch
    trainable,_=partition(model)
    if type(optimizer) is not torch.optim.AdamW or len(optimizer.param_groups)!=1:
        raise ValueError("Expected single AdamW group")
    g=optimizer.param_groups[0]
    if (list(map(id,g["params"]))!=list(map(id,trainable.values())) or g["lr"]!=LR
        or g["betas"]!=(0.9,0.999) or g["eps"]!=1e-8 or g["weight_decay"]!=0.0
        or g["amsgrad"] or g["maximize"] or g.get("capturable") or g.get("differentiable")
        or g.get("foreach") or g.get("fused")):
        raise ValueError("Optimizer configuration differs")
    return trainable

def step(model,optimizer,encoded,index):
    import torch
    trainable=check_optimizer(model,optimizer);_,frozen=partition(model)
    batch=batch_order(encoded,index)
    before=tensor_digest(trainable);base_before=tensor_digest(frozen)
    device=next(iter(trainable.values())).device
    # Token-weighted cross entropy, including assistant EOS but never prompt.
    total=sum(sum(v!=-100 for v in labels) for _,labels in batch)
    if total<=0:raise ValueError("Empty supervised token set")
    torch.manual_seed(SEED+index)
    model.train();optimizer.zero_grad(set_to_none=True)
    weighted=0.0
    try:
        for ids,labels in batch:
            if not 2<=len(ids)==len(labels)<=MAX_SEQUENCE or labels[0]!=-100 or any(y not in (-100,x) for x,y in zip(ids,labels)):
                raise ValueError("Invalid encoded sequence")
            count=sum(v!=-100 for v in labels)
            if count<=0:raise ValueError("Empty completion")
            x=torch.tensor([ids],device=device,dtype=torch.long)
            y=torch.tensor([labels],device=device,dtype=torch.long)
            loss=model(input_ids=x,attention_mask=torch.ones_like(x),labels=y,use_cache=False).loss
            if not torch.isfinite(loss):raise RuntimeError("Nonfinite loss")
            (loss*(count/total)).backward()
            weighted+=float(loss.detach())*count/total
        if any(p.grad is not None for p in frozen.values()):raise RuntimeError("Frozen gradient detected")
        if any(p.grad is None or not bool(torch.isfinite(p.grad).all()) for p in trainable.values()):
            raise RuntimeError("Missing or nonfinite adapter gradient")
        norm=torch.nn.utils.clip_grad_norm_(list(trainable.values()),1.0,error_if_nonfinite=True)
        if float(norm)<=0:raise RuntimeError("Zero gradient")
        optimizer.step()
        if any(not bool(torch.isfinite(p).all()) for p in trainable.values()):raise RuntimeError("Nonfinite adapter")
        after=tensor_digest(trainable);base_after=tensor_digest(frozen)
        if before==after or base_before!=base_after:raise RuntimeError("Parameter integrity failure")
        return {"step":index+1,"examples":len(batch),"supervised_tokens":total,"loss":weighted,
                "gradient_norm_before_clip":float(norm),"adapter_before_sha256":before,
                "adapter_after_sha256":after,"base_sha256":base_after,
                "base_unchanged":True,"adapter_changed":True}
    finally:
        optimizer.zero_grad(set_to_none=True);model.eval()

def binding(encoded):
    return {"configuration_sha256":checksum(candidate()),"encoded_sha256":checksum(encoded),
            "implementation_sha256":sha256(Path(__file__).read_bytes()).hexdigest()}

def checkpoint(model,optimizer,encoded,directory,completed_steps):
    import torch
    from safetensors.torch import save_file
    trainable=check_optimizer(model,optimizer);_,frozen=partition(model)
    if type(completed_steps) is not int or not 1<=completed_steps<=MAX_STEPS:raise ValueError("Invalid checkpoint step")
    state={}
    for name,p in trainable.items():
        s=optimizer.state[p]
        if set(s)!={"step","exp_avg","exp_avg_sq"} or float(s["step"])!=completed_steps:
            raise ValueError("Unexpected optimizer state")
        for key,t in s.items():
            if not torch.isfinite(t).all():raise ValueError("Nonfinite state")
            state[name+"::"+key]=t.detach().cpu().contiguous().clone()
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=False)
    adapter=directory/"adapter.safetensors";opt=directory/"optimizer.safetensors"
    save_file({n:p.detach().cpu().contiguous().clone() for n,p in trainable.items()},str(adapter))
    save_file(state,str(opt))
    report={"protocol":VERSION,"binding":binding(encoded),"completed_steps":completed_steps,
            "base_sha256":tensor_digest(frozen),"adapter_sha256":tensor_digest(trainable),
            "optimizer_state_sha256":tensor_digest(state),
            "files":{p.name:digest_file(p) for p in (adapter,opt)},
            "rehearsal_only":True,"automatic_promotion":False}
    report["sha256"]=checksum(report)
    # Manifest written last: incomplete directory is not a valid checkpoint.
    with (directory/"manifest.json").open("x",encoding="utf-8") as f:json.dump(report,f,indent=2,allow_nan=False)
    return report

def restore(model,optimizer,encoded,directory,*,expected_sha256):
    import torch
    from safetensors.torch import load_file
    trainable=check_optimizer(model,optimizer);_,frozen=partition(model)
    root=Path(directory)
    if root.is_symlink() or not root.is_dir() or {p.name for p in root.iterdir()}!={"manifest.json","adapter.safetensors","optimizer.safetensors"}:
        raise ValueError("Invalid checkpoint directory")
    digest_file(root/"manifest.json")
    r=read_json(root/"manifest.json")
    if (r.get("sha256")!=expected_sha256 or checksum({k:v for k,v in r.items() if k!="sha256"})!=expected_sha256
        or r.get("protocol")!=VERSION or r.get("binding")!=binding(encoded)
        or r.get("base_sha256")!=tensor_digest(frozen)
        or r.get("rehearsal_only") is not True or r.get("automatic_promotion") is not False):
        raise ValueError("Checkpoint binding or commitment mismatch")
    n=r["completed_steps"]
    if type(n) is not int or not 1<=n<=MAX_STEPS:raise ValueError("Invalid saved step")
    if any(digest_file(root/name)!=r["files"][name] for name in ("adapter.safetensors","optimizer.safetensors")):
        raise ValueError("Checkpoint file digest mismatch")
    weights=load_file(str(root/"adapter.safetensors"),device="cpu")
    states=load_file(str(root/"optimizer.safetensors"),device="cpu")
    if set(weights)!=set(trainable) or set(states)!={name+"::"+key for name in trainable for key in ("step","exp_avg","exp_avg_sq")}:
        raise ValueError("Checkpoint tensor names mismatch")
    if tensor_digest(weights)!=r["adapter_sha256"] or tensor_digest(states)!=r["optimizer_state_sha256"]:
        raise ValueError("Checkpoint tensor digest mismatch")
    # Validate every tensor before mutating the live model.
    for name,p in trainable.items():
        w=weights[name]
        if w.shape!=p.shape or w.dtype!=p.dtype or not torch.isfinite(w).all():raise ValueError("Invalid adapter tensor")
        for key in ("exp_avg","exp_avg_sq"):
            t=states[name+"::"+key]
            if t.shape!=p.shape or t.dtype!=p.dtype or not torch.isfinite(t).all() or (key=="exp_avg_sq" and bool((t<0).any())):
                raise ValueError("Invalid optimizer tensor")
        t=states[name+"::step"]
        if t.shape!=torch.Size([]) or t.dtype!=torch.float32 or float(t)!=n:raise ValueError("Invalid optimizer step")
    with torch.no_grad():
        for name,p in trainable.items():
            p.copy_(weights[name].to(p.device))
            optimizer.state[p]={"step":states[name+"::step"].clone(),
                                **{key:states[name+"::"+key].to(p.device).clone() for key in ("exp_avg","exp_avg_sq")}}
    return n

def readiness():
    return {"protocol":VERSION,"rehearsal_max_optimizer_steps":MAX_STEPS,"full_training_enabled":False,
            "real_qwen_preflight_verified":False,"training_data_rights_approved":False,
            "external_suite_verified":False,"technical_pilot_ready":False,"automatic_promotion":False}
