"""Explicit V4 CPU experiment; scheduled rehearsal and real checkpoint restoration."""
import argparse
import asyncio
import math
from pathlib import Path
from .contracts import ModelRequest
from .sapiens_curriculum import digest
from .sapiens_independent import read
from .sapiens_training import MODEL,REVISION,BATCH,SEED,encode,tensor_digest,score
from .sapiens_method_learning import mean_logprob,ranking_loss
from .sapiens_v3_preflight import lineage
from .sapiens_v3_runner import META,resource_check,restore,save,write
from .sapiens_v4_balanced import normalize
from .sapiens_v4_rehearsal import corpus,plan,validate
from .sapiens_v4_evidence import generate,commitments,historical_prompts
from .sapiens_v4_selection import Selection,STEPS

LR=0.0003
METHOD_WEIGHT=0.25
OUTPUT_TOKENS=32

def ordered_rows(sources,batches):
    lookup={(s,r["id"]):r for s,rows in sources.items() for r in rows}
    keys=[(x["source"],x["id"]) for b in batches for x in b]
    if len(batches)!=208 or any(len(b)!=BATCH for b in batches) or len(keys)!=832 or len(set(keys))!=832 or set(keys)!=set(lookup):
        raise ValueError("Invalid schedule or missing training records")
    return [lookup[k] for k in keys]

async def observe(cpu,adapters,rows):
    h=tensor_digest(adapters);records=[]
    for r in rows:
        result=await cpu.generate(ModelRequest(r["prompt"],OUTPUT_TOKENS))
        if result.provider!=MODEL+"@"+REVISION:raise ValueError("Wrong provider")
        records.append({"id":r["id"],"completed":True,"output":result.text})
    if tensor_digest(adapters)!=h:raise RuntimeError("Evaluation changed adapter")
    return {"suite_sha256":digest(rows),"adapter_sha256":h,"records":records}

def snapshot(path,adapters):
    if path.exists() or path.with_suffix(".tmp").exists():raise FileExistsError(path)
    if any(not p.isfinite().all() for p in adapters.values()):raise ValueError("Nonfinite checkpoint tensor")
    h=tensor_digest(adapters)
    save(path,adapters,{"adapter_after_sha256":h})
    return h

def restore_snapshot(torch,adapters,path,expected):
    from safetensors import safe_open
    from safetensors.torch import load_file
    from .sapiens_independent import validate_hash
    validate_hash(expected)
    if not path.is_file() or path.stat().st_size>8_000_000:raise ValueError("Invalid checkpoint file size")
    with safe_open(str(path),framework="pt",device="cpu") as f:
        if f.metadata()!=META:raise ValueError("Checkpoint metadata mismatch")
    data=load_file(str(path),device="cpu")
    if set(data)!=set(adapters) or tensor_digest(data)!=expected:raise ValueError("Checkpoint digest mismatch")
    with torch.no_grad():
        for n,p in adapters.items():
            t=data[n]
            if p.shape!=t.shape or p.dtype!=t.dtype or not torch.isfinite(t).all():raise ValueError("Invalid checkpoint tensor")
        for n,p in adapters.items():p.copy_(data[n])
    if tensor_digest(adapters)!=expected:raise RuntimeError("Checkpoint restore failed")

def tensors(torch,encoded,pad):
    length=max(len(x) for x,_ in encoded)
    return (torch.tensor([x+[pad]*(length-len(x)) for x,_ in encoded]),
            torch.tensor([y+[-100]*(length-len(y)) for _,y in encoded]),
            torch.tensor([[1]*len(x)+[0]*(length-len(x)) for x,_ in encoded]))

def optimize(cpu,adapters,rows,selection,out):
    torch=cpu.torch;model=cpu.model
    if cpu.name!=MODEL or cpu.revision!=REVISION:raise ValueError("Wrong base model")
    actual={n:p for n,p in model.named_parameters() if p.requires_grad}
    if not adapters or set(actual)!=set(adapters) or any(actual[n] is not adapters[n] for n in actual):raise ValueError("Wrong trainable tensors")
    frozen={n:p for n,p in model.named_parameters() if not p.requires_grad}
    base=tensor_digest(frozen);initial=tensor_digest(adapters)
    torch.manual_seed(SEED)
    encoded=[encode(cpu.tokenizer,r) for r in rows]
    negative={}
    for i,r in enumerate(rows):
        if "rejected" in r:
            if not score(r["chosen"],r)["correct"] or not score(r["rejected"],r)["candidate"] or score(r["rejected"],r)["correct"]:
                raise ValueError("Invalid contrastive target")
            negative[i]=encode(cpu.tokenizer,{**r,"chosen":r["rejected"]})
    pad=cpu.tokenizer.pad_token_id
    if pad is None:pad=cpu.tokenizer.eos_token_id
    optimizer=torch.optim.AdamW(list(adapters.values()),lr=LR)
    losses=[];ranking=[];evaluations=[]
    def check(step):
        optimizer.zero_grad(set_to_none=True)
        model.eval()
        with torch.no_grad():report=asyncio.run(observe(cpu,adapters,list(selection.rows)))
        h=report["adapter_sha256"]
        write(out/f"development-{step:03d}.json",report)
        result=selection.observe(step,h,report)
        evaluations.append({"step":step,"observations_sha256":digest(report)})
        if result["improved"]:snapshot(out/f"checkpoint-{step:03d}.safetensors",adapters)
        return result
    # Baseline remains recoverable even if no candidate passes selection.
    check(0)
    try:
        for start in range(0,len(rows),BATCH):
            model.train()
            inputs,labels,mask=tensors(torch,encoded[start:start+BATCH],pad)
            optimizer.zero_grad(set_to_none=True)
            positive=model(input_ids=inputs,labels=labels,attention_mask=mask,use_cache=False)
            loss=positive.loss
            idx=[i for i in range(start,start+BATCH) if i in negative]
            if idx:
                ni,ny,nm=tensors(torch,[negative[i] for i in idx],pad)
                neg=model(input_ids=ni,labels=ny,attention_mask=nm,use_cache=False)
                local=[i-start for i in idx]
                rank=ranking_loss(torch,mean_logprob(torch,positive.logits[local],labels[local]),mean_logprob(torch,neg.logits,ny))
                loss=loss+METHOD_WEIGHT*rank
                ranking.append({"step":len(losses)+1,"pairs":len(idx),"loss":float(rank.detach())})
            if not torch.isfinite(loss):raise RuntimeError("Nonfinite loss")
            loss.backward()
            torch.nn.utils.clip_grad_norm_(list(adapters.values()),1.0,error_if_nonfinite=True)
            optimizer.step();losses.append(float(loss.detach()))
            del positive,loss
            if idx:del neg,rank
            if len(losses) in STEPS[1:] and check(len(losses))["halt"]:break
        selected=selection.manifest()
        restore_snapshot(torch,adapters,out/f"checkpoint-{selected['selected_step']:03d}.safetensors",selected["selected_adapter_sha256"])
        selection.verify_restored(tensor_digest(adapters))
        if tensor_digest(frozen)!=base:raise RuntimeError("Frozen base changed")
        if any(not math.isfinite(x) or x<0 for x in losses):raise RuntimeError("Invalid loss evidence")
        after=tensor_digest(adapters)
        snapshot(out/"adapter.safetensors",adapters)
        return {"optimizer_steps":len(losses),"examples":len(losses)*BATCH,"planned_examples":len(rows),
                "losses":losses,"ranking_losses":ranking,"method_weight":METHOD_WEIGHT,"learning_rate":LR,
                "adapter_before_sha256":initial,"adapter_after_sha256":after,"base_before_sha256":base,
                "base_after_sha256":base,"base_unchanged":True,"weights_changed":after!=initial,
                "training_performed":True,"selection":selected,"evaluations":evaluations,"release_ready":False}
    except BaseException:
        restore_snapshot(torch,adapters,out/"checkpoint-000.safetensors",initial)
        raise
    finally:model.eval()

def execute(source,out,allow_download=False):
    from .sapiens_cpu import CPUModel
    resources=resource_check()
    sources=corpus();batches=plan();schedule=validate(batches)
    rows=ordered_rows(sources,batches)
    splits=generate(sources);hashes=commitments(splits)
    forbidden=historical_prompts(sources)|{normalize(r["prompt"]) for r in splits["final"]}
    selector=Selection(splits["development"],hashes["development"],forbidden)
    initial,arith,previous=(read(source/p) for p in ("initial.json","arithmetic.json","training.json"))
    previous_hashes=lineage(initial,arith,previous)
    out.mkdir(parents=True,exist_ok=False)
    write(out/"preflight.json",{"resources":resources,"schedule":schedule,"suite_commitments":hashes,"source_hashes":previous_hashes})
    write(out/"schedule.json",batches)
    cpu=CPUModel(MODEL,REVISION,allow_download)
    adapters=restore(cpu,source/"adapter.safetensors",previous)
    result=optimize(cpu,adapters,rows,selector,out)
    result["suite_commitments"]=hashes;result["schedule_sha256"]=schedule["schedule_sha256"]
    write(out/"training.json",result)
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--confirm",choices=("TRAIN-V4",),required=True)
    p.add_argument("--allow-download",action="store_true")
    a=p.parse_args();execute(a.source,a.output,a.allow_download)

if __name__=="__main__":main()
