"""LOGOS 14B V2 bounded LoRA runner. No cloud lifecycle or automatic promotion.
Requires explicit training permission, an external provider stopAt, and local weights.
Checkpoint is an adapter snapshot, not an exact optimizer-state resume.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import random
import time

def sha(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for chunk in iter(lambda:f.read(1<<20),b""): h.update(chunk)
    return h.hexdigest()

def load_split(root, name, manifest):
    if name not in ("train","validation"): raise ValueError("holdout forbidden")
    p=root/(name+".jsonl"); spec=manifest["splits"][name]
    if sha(p)!=spec["sha256"]: raise ValueError("corpus hash mismatch")
    rows=[json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()]
    if len(rows)!=spec["count"] or any(r["split"]!=name for r in rows):
        raise ValueError("invalid split")
    if len({r["id"] for r in rows})!=len(rows): raise ValueError("duplicate id")
    return rows

def encode(row,tok):
    u,a=row["messages"]
    if u["role"]!="user" or a["role"]!="assistant": raise ValueError("bad role")
    prefix=tok.apply_chat_template([u],tokenize=True,add_generation_prompt=True,enable_thinking=False)
    answer=tok.encode(a["content"],add_special_tokens=False)
    if tok.eos_token_id is None or not prefix or not answer or tok.decode(answer,skip_special_tokens=False)!=a["content"]:
        raise ValueError("bad tokenization")
    ids=prefix+answer+[tok.eos_token_id]
    if len(ids)>512: raise ValueError("context too long")
    return ids,[-100]*len(prefix)+answer+[tok.eos_token_id]

def batch(row,device):
    import torch
    ids,labels=row
    return dict(input_ids=torch.tensor([ids],device=device),
        attention_mask=torch.ones((1,len(ids)),dtype=torch.long,device=device),
        labels=torch.tensor([labels],device=device))

def measure(net,rows,device,check):
    import torch
    net.eval(); loss=0.; tokens=0
    with torch.no_grad():
        for row in rows:
            check(); b=batch(row,device); n=int((b["labels"][:,1:]!=-100).sum())
            v=float(net(**b).loss)
            if not math.isfinite(v) or n<=0: raise ValueError("invalid evaluation")
            loss+=v*n; tokens+=n
    return loss/tokens

def step(net,row,device,opt,params):
    import torch
    net.train(); opt.zero_grad(set_to_none=True)
    loss=net(**batch(row,device)).loss
    if not torch.isfinite(loss): raise ValueError("nonfinite loss")
    loss.backward()
    torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True)
    opt.step()
    return float(loss.detach())

def snapshot(net,out,n,losses):
    dest=out/f"step-{n:06d}"
    temp=out/f".step-{n:06d}.tmp"
    temp.mkdir()
    net.save_pretrained(temp,safe_serialization=True)
    weights=temp/"adapter_model.safetensors"
    if not weights.is_file(): raise ValueError("missing adapter")
    info={"steps":n,"losses":losses,"adapter_sha256":sha(weights),"promoted":False}
    (temp/"checkpoint.json").write_text(json.dumps(info,allow_nan=False),encoding="utf-8")
    temp.rename(dest)
    return info

def run(args):
    if not args.allow_training: raise PermissionError("explicit training approval required")
    if not 1<=args.steps<=2400 or not 60<=args.seconds<=2100: raise ValueError("bounds")
    if args.stop_at<=time.time()+args.seconds+180: raise ValueError("insufficient external stop margin")
    start=time.monotonic()
    def check():
        if time.monotonic()-start>=args.seconds or time.time()>=args.stop_at-180:
            raise TimeoutError("deadline reached")
    os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1")
    import torch
    from transformers import AutoModelForCausalLM,AutoTokenizer
    from peft import LoraConfig,get_peft_model
    from super_professeur.logos_candidate import verify
    from super_professeur.logos_qwen3 import check_reference,PARAMETERS,ORIGIN
    base=args.base.resolve(strict=True); corpus=args.corpus.resolve(strict=True)
    out=args.out.resolve()
    if out.exists() or any(p==out or p in out.parents or out in p.parents for p in (base,corpus)):
        raise ValueError("fresh separate output required")
    ref=json.loads(args.reference.read_text())
    if ref["origin"]!=ORIGIN or ref["revision"]!="40c069824f4251a91eefaf281ebe4c544efd3e18":
        raise ValueError("unexpected base revision")
    check_reference(verify(base,ref))
    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported() or torch.cuda.mem_get_info()[0]<38_000_000_000:
        raise RuntimeError("BF16 GPU with sufficient free VRAM required")
    manifest=json.loads((corpus/"manifest.json").read_text())
    if manifest["schema"]!="logos14b-v2-sft-1" or sha(corpus/"manifest.json")!=args.manifest_sha:
        raise ValueError("unapproved manifest")
    train=load_split(corpus,"train",manifest); val=load_split(corpus,"validation",manifest)
    if len(train)!=2400 or len(val)!=600 or {r["id"] for r in train}&{r["id"] for r in val}:
        raise ValueError("split leakage or count")
    rng=random.Random(1409); rng.shuffle(train)
    # Fixed stratified validation subset, never use held-out examples.
    chosen=[]
    for source in ("algebra","newton","cosmos","genesis","athena"):
        chosen+=sorted((r for r in val if r["source"]==source),key=lambda r:r["id"])[:8]
    if len(chosen)!=40: raise ValueError("validation subset")
    tok=AutoTokenizer.from_pretrained(base,local_files_only=True,trust_remote_code=False)
    train=[encode(r,tok) for r in train]; val=[encode(r,tok) for r in chosen]
    check(); torch.manual_seed(1409)
    net,info=AutoModelForCausalLM.from_pretrained(base,local_files_only=True,trust_remote_code=False,
        use_safetensors=True,dtype=torch.bfloat16,device_map={"":"cuda:0"},
        output_loading_info=True,attn_implementation="sdpa")
    if any(info.get(k) for k in ("missing_keys","unexpected_keys","mismatched_keys","error_msgs")) or sum(p.numel() for p in net.parameters())!=PARAMETERS:
        raise ValueError("wrong or incomplete base")
    net.requires_grad_(False); net.config.use_cache=False
    before=measure(net,val,"cuda",check)
    net=get_peft_model(net,LoraConfig(r=4,lora_alpha=8,lora_dropout=0.,bias="none",task_type="CAUSAL_LM",
        target_modules=["q_proj","v_proj"],layers_to_transform=list(range(32,40))))
    params=[p for p in net.parameters() if p.requires_grad]
    if sum(p.numel() for p in params)!=524288 or any("lora_" not in k for k,p in net.named_parameters() if p.requires_grad):
        raise ValueError("unexpected trainable parameters")
    opt=torch.optim.AdamW(params,lr=5e-5)
    out.mkdir(mode=0o700,parents=True); losses=[]; latest=None; after=None; status="complete"
    try:
        for row in train[:args.steps]:
            check(); losses.append(step(net,row,"cuda",opt,params))
            if len(losses)%24==0:
                latest=snapshot(net,out,len(losses),losses)
                print(json.dumps({"steps":len(losses),"loss":losses[-1]}),flush=True)
        if not latest or latest["steps"]!=len(losses): latest=snapshot(net,out,len(losses),losses)
        after=measure(net,val,"cuda",check)
    except TimeoutError:
        status="deadline"
        if losses and (not latest or latest["steps"]!=len(losses)):
            latest=snapshot(net,out,len(losses),losses)
    report={"status":status,"steps":len(losses),"before_validation_loss":before,
        "after_validation_loss":after,"checkpoint":latest,"manifest_sha256":args.manifest_sha,
        "validation_count":40,"qualified":False,"promoted":False}
    (out/"report.json").write_text(json.dumps(report,allow_nan=False),encoding="utf-8")
    print(json.dumps(report,allow_nan=False),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("base","reference","corpus","out"): p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--manifest-sha",required=True)
    p.add_argument("--stop-at",type=float,required=True,help="provider stop epoch seconds")
    p.add_argument("--seconds",type=int,required=True)
    p.add_argument("--steps",type=int,default=240)
    p.add_argument("--allow-training",action="store_true")
    run(p.parse_args())
