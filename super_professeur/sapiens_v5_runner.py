"""V5 stage 09: explicit bounded CPU experiment, never started by CI."""
import argparse
import asyncio
import hashlib
import math
import tempfile
import zipfile
from pathlib import Path
from .sapiens_curriculum import digest
from .sapiens_independent import read
from .sapiens_training import MODEL,REVISION,SEED,encode,score,tensor_digest
from .sapiens_method_learning import mean_logprob,ranking_loss
from .sapiens_v3_preflight import lineage
from .sapiens_v3_runner import resource_check,restore,write
from .sapiens_v4_runner import observe,snapshot,restore_snapshot,tensors
from .sapiens_v5_audit import audit,evidence
from .sapiens_v5_retention import anchors
from .sapiens_v5_generalization import corrective_corpus
from .sapiens_v5_adaptive import AdaptiveSchedule
from .sapiens_v5_selection import Selection

SOURCE_SHA="0c37967a0d5af8f4fb22a8a716bad44d180a57727aa29fb9e83f73cc59e941ca"
FILES=("adapter.safetensors","initial.json","arithmetic.json","training.json")
METHOD_WEIGHT=0.25

def unpack_source(archive,directory):
    if not archive.is_file() or archive.stat().st_size>8_000_000:raise ValueError("Invalid source archive size")
    data=archive.read_bytes()
    if hashlib.sha256(data).hexdigest()!=SOURCE_SHA:raise ValueError("Source archive digest mismatch")
    import io
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for name in FILES:
            info=z.getinfo(name)
            if info.file_size>8_000_000:raise ValueError("Oversized source member")
            with (directory/name).open("xb") as f:f.write(z.read(info))
    initial,arithmetic,mixed=(read(directory/p) for p in FILES[1:])
    hashes=lineage(initial,arithmetic,mixed)
    return mixed,hashes

def prepare(tokenizer,sources):
    positive={};negative={}
    for source,rows in sources.items():
        for row in rows:
            key=(source,row["id"])
            if key in positive:raise ValueError("Duplicate source row")
            positive[key]=encode(tokenizer,row)
            if "rejected" in row:
                if not score(row["chosen"],row)["correct"] or not score(row["rejected"],row)["candidate"] or score(row["rejected"],row)["correct"]:
                    raise ValueError("Invalid historical contrastive target")
                negative[key]=encode(tokenizer,{**row,"chosen":row["rejected"]})
    if len(positive)!=736:raise ValueError("Wrong positive budget")
    for ids,labels in list(positive.values())+list(negative.values()):
        if not ids or len(ids)!=len(labels) or labels[-1]!=tokenizer.eos_token_id or all(x==-100 for x in labels):raise ValueError("Invalid completion encoding")
    return positive,negative,{"positives":len(positive),"negatives":len(negative),
      "max_tokens":max(len(ids) for ids,_ in list(positive.values())+list(negative.values()))}

def batch_keys(batches,known,seen):
    if len(batches)!=46:raise ValueError("Wrong block size")
    keys=[]
    for batch in batches:
        if len(batch)!=4 or sum(r["source"]=="corrective" for r in batch)!=2:raise ValueError("Wrong batch mix")
        keys.append([(r["source"],r["id"]) for r in batch])
    flat=[k for batch in keys for k in batch]
    if len(set(flat))!=184 or set(flat)&seen or not set(flat)<=known:raise ValueError("Duplicate or unknown training exposure")
    return keys

def feedback_rows(batches,lookup):
    result=[]
    for batch in batches:
        fresh=[lookup[k] for k in batch if k[0]=="corrective"]
        if {r["language"] for r in fresh}!={"en","fr"}:raise ValueError("Wrong corrective language mix")
        result.extend(sorted(fresh,key=lambda r:r["language"]))
    return result

def perturbation_restore(torch,adapters,path):
    """Exercise a real changed tensor then restore the entire immutable snapshot."""
    before=snapshot(path,adapters)
    try:
        with torch.no_grad():
            parameter=next(p for p in adapters.values() if p.numel())
            # Assign to a full contiguous parameter without relying on a reshape view.
            value=0.0 if bool(parameter.detach().ne(0).any()) else 1.0
            parameter.fill_(value)
        changed=tensor_digest(adapters)
        if changed==before:raise RuntimeError("Perturbation did not change adapter")
    finally:
        restore_snapshot(torch,adapters,path,before)
    restored=tensor_digest(adapters)
    if restored!=before:raise RuntimeError("Perturbation recovery failed")
    return {"before_sha256":before,"perturbed_sha256":changed,"restored_sha256":restored}

def optimize(cpu,adapters,sources,suites,out):
    torch=cpu.torch;model=cpu.model
    if cpu.name!=MODEL or cpu.revision!=REVISION:raise ValueError("Unexpected model")
    actual={n:p for n,p in model.named_parameters() if p.requires_grad}
    if not adapters or set(actual)!=set(adapters) or any(actual[n] is not adapters[n] for n in actual):raise ValueError("Wrong trainable tensors")
    frozen={n:p for n,p in model.named_parameters() if not p.requires_grad}
    base=tensor_digest(frozen);initial=tensor_digest(adapters)
    torch.manual_seed(SEED)
    positive,negative,tokenizer_report=prepare(cpu.tokenizer,sources)
    write(out/"tokenizer.json",tokenizer_report)
    lookup={(s,r["id"]):r for s,rows in sources.items() for r in rows}
    planner=AdaptiveSchedule(sources["corrective"])
    selector=Selection(suites["development"],digest(suites["development"]),initial,{r["prompt"] for r in suites["final"]})
    pad=cpu.tokenizer.pad_token_id
    if pad is None:pad=cpu.tokenizer.eos_token_id
    def new_optimizer():return torch.optim.AdamW(list(adapters.values()),lr=0.0001)
    optimizer=new_optimizer()
    losses=[];ranking=[];seen=set();events=[]
    def check(step,block_losses=None):
        model.eval()
        report=asyncio.run(observe(cpu,adapters,suites["development"]))
        write(out/f"development-{step:03d}.json",report)
        decision=selector.observe(step,report["adapter_sha256"],report,block_losses)
        if decision["selected"]:
            if snapshot(out/f"checkpoint-{step:03d}.safetensors",adapters)!=report["adapter_sha256"]:raise RuntimeError("Checkpoint identity changed")
        return decision
    # Keep an immutable baseline snapshot before entering optimization.
    check(0)
    try:
        for block in range(4):
            raw=planner.next_block()
            batches=batch_keys(raw,set(lookup),seen)
            write(out/f"batches-{block+1}.json",raw)
            block_losses=[]
            for batch in batches:
                step=len(losses)+1
                rate=selector.rate(step)
                for group in optimizer.param_groups:group["lr"]=rate
                model.train();optimizer.zero_grad(set_to_none=True)
                x,y,m=tensors(torch,[positive[k] for k in batch],pad)
                pos=model(input_ids=x,labels=y,attention_mask=m,use_cache=False)
                loss=pos.loss
                idx=[i for i,k in enumerate(batch) if k in negative]
                if idx:
                    nx,ny,nm=tensors(torch,[negative[batch[i]] for i in idx],pad)
                    neg=model(input_ids=nx,labels=ny,attention_mask=nm,use_cache=False)
                    rank=ranking_loss(torch,mean_logprob(torch,pos.logits[idx],y[idx]),mean_logprob(torch,neg.logits,ny))
                    loss=loss+METHOD_WEIGHT*rank
                    ranking.append({"step":step,"pairs":len(idx),"loss":float(rank.detach())})
                if not torch.isfinite(loss) or float(loss.detach())<0:raise RuntimeError("Invalid loss")
                loss.backward()
                torch.nn.utils.clip_grad_norm_(list(adapters.values()),1.0,error_if_nonfinite=True)
                optimizer.step()
                if any(not p.isfinite().all() for p in adapters.values()):raise RuntimeError("Nonfinite adapter")
                value=float(loss.detach());losses.append(value);block_losses.append(value);seen.update(batch)
                del pos,loss
                if idx:del neg,rank
            optimizer.zero_grad(set_to_none=True)
            model.eval()
            # Observe the actual just-trained state; no heldout rows in adaptive feedback.
            feedback=asyncio.run(observe(cpu,adapters,feedback_rows(batches,lookup)))
            write(out/f"feedback-{block+1}.json",feedback)
            planner.observe(feedback["records"])
            decision=check(len(losses),block_losses)
            if decision["adapter_sha256"]!=feedback["adapter_sha256"]:raise RuntimeError("Feedback state mismatch")
            event={"block":block+1,"step":len(losses),"feedback_sha256":digest(feedback),"batches_sha256":digest(raw)}
            action=decision["rate_decision"]
            if action["restore_best"]:
                restore_snapshot(torch,adapters,out/f"checkpoint-{decision['selected_step']:03d}.safetensors",decision["selected_adapter_sha256"])
                if action["reset_optimizer"]:optimizer=new_optimizer()
                restored=tensor_digest(adapters)
                selector.acknowledge_restore(restored,action["reset_optimizer"])
                event["restoration"]={"adapter_sha256":restored,"optimizer_reset":action["reset_optimizer"]}
            events.append(event)
            if action["halt"]:break
        result=selector.manifest()
        if not result["selection_complete"] or tensor_digest(adapters)!=result["selected_adapter_sha256"]:raise RuntimeError("Selection not restored")
        if tensor_digest(frozen)!=base or len(seen)!=len(losses)*4:raise RuntimeError("Frozen base or exposure mismatch")
        if len(losses) not in (92,138,184) or any(not math.isfinite(v) or v<0 for v in losses):raise RuntimeError("Unexpected experiment length")
        after=snapshot(out/"adapter.safetensors",adapters)
        return {"optimizer_steps":len(losses),"examples":len(seen),"planned_examples":736,
            "losses":losses,"ranking_losses":ranking,"method_weight":METHOD_WEIGHT,
            "adapter_before_sha256":initial,"adapter_after_sha256":after,"base_before_sha256":base,"base_after_sha256":base,
            "base_unchanged":True,"weights_changed":initial!=after,"selection":result,"schedule":planner.manifest(),
            "events":events,"training_performed":True,"final_holdout_evaluated":False,"release_ready":False}
    except BaseException:
        restore_snapshot(torch,adapters,out/"checkpoint-000.safetensors",initial)
        raise
    finally:model.eval()

def execute(archive,out,mode,allow_download=False,*,approved_preflight=None):
    if mode not in ("preflight","train"):raise ValueError("Unexpected mode")
    resources=resource_check();software=audit()
    sources={**anchors(),"corrective":corrective_corpus()};suites=evidence()
    with tempfile.TemporaryDirectory() as tmp:
        directory=Path(tmp)
        previous,hashes=unpack_source(archive,directory)
        out.mkdir(parents=True,exist_ok=False)
        from .sapiens_cpu import CPUModel
        cpu=CPUModel(MODEL,REVISION,allow_download)
        adapters=restore(cpu,directory/"adapter.safetensors",previous)
        positive,negative,token_info=prepare(cpu.tokenizer,sources)
        initial=tensor_digest(adapters)
        first=next(iter(positive.values()))
        x,y,m=tensors(cpu.torch,[first],cpu.tokenizer.eos_token_id)
        with cpu.torch.no_grad():
            loss=cpu.model(input_ids=x,labels=y,attention_mask=m,use_cache=False).loss
        if not cpu.torch.isfinite(loss) or tensor_digest(adapters)!=initial:raise RuntimeError("Preflight forward failed")
        frozen={n:p for n,p in cpu.model.named_parameters() if not p.requires_grad}
        if tensor_digest(frozen)!=previous["base_after_sha256"]:raise RuntimeError("Preflight changed frozen base")
        restoration=perturbation_restore(cpu.torch,adapters,out/"preflight-adapter.safetensors")
        if tensor_digest(frozen)!=previous["base_after_sha256"]:raise RuntimeError("Restore changed frozen base")
        write(out/"preflight.json",{"resources":resources,"software":software,"source_hashes":hashes,
          "source_archive_sha256":SOURCE_SHA,"tokenizer":token_info,"adapter_sha256":initial,
          "forward_loss":float(loss),"restore_verified":True,"perturbation_restore":restoration,"training_performed":False})
        if mode=="preflight":return
        if approved_preflight is not None:
            from .sapiens_v5_authorized_training import verify_runtime
            verify_runtime(approved_preflight,read(out/"preflight.json"))
        result=optimize(cpu,adapters,sources,suites,out)
        result["source_hashes"]=hashes;result["source_archive_sha256"]=SOURCE_SHA
        result["suite_commitments"]={k:digest(v) for k,v in suites.items()}
        write(out/"training.json",result)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-archive",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--mode",choices=("preflight","train"),required=True)
    p.add_argument("--confirm",required=True)
    p.add_argument("--allow-download",action="store_true")
    a=p.parse_args()
    if a.confirm!=("PREFLIGHT-V5" if a.mode=="preflight" else "TRAIN-V5"):p.error("Explicit matching confirmation required")
    execute(a.source_archive,a.output,a.mode,a.allow_download)

if __name__=="__main__":main()
