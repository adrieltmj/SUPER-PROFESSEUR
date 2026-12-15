"""Bounded V4 training engine. No implicit download, execution or promotion."""
import random
import math

from .sapiens_curriculum import digest
from .sapiens_curriculum_v4 import generate,validate
from .sapiens_v4_bilingual import build as bilingual_build,objective as bilingual_loss
from .sapiens_v4_structure import alternatives,objective as structural_loss
from .sapiens_contrastive_v3 import completion_nll,contrast_objective,pair_encodings
from .sapiens_training import attach,encode,tensor_digest,SEED,BATCH
from .sapiens_v3_device import check_device

LR=0.0001


def schedule():
    splits=generate()
    manifest=validate(splits)
    groups,bilingual=bilingual_build()
    rng=random.Random(SEED)
    legacy=splits["train"][:704]
    structural=splits["train"][704:]
    rng.shuffle(legacy)
    rng.shuffle(structural)
    batches=[("legacy",legacy[i:i+BATCH]) for i in range(0,len(legacy),BATCH)]
    batches.extend(("structural",structural[i:i+BATCH]) for i in range(0,len(structural),BATCH))
    batches.extend(("bilingual",g) for g in groups)
    rng.shuffle(batches)
    ids=[r["id"] for _,batch in batches for r in batch]
    if len(batches)!=368 or len(ids)!=1472 or len(set(ids))!=1472:
        raise ValueError("Invalid training schedule")
    return batches,{"curriculum_sha256":manifest["corpus_sha256"],
                    "bilingual_sha256":bilingual["bilingual_sha256"],
                    "schedule_sha256":digest(batches),"examples":len(ids),"steps":len(batches)}


def batch_loss(provider,kind,rows,device):
    torch=provider.torch
    model=provider.model
    tokenizer=provider.tokenizer
    pad=tokenizer.pad_token_id
    if pad is None:pad=tokenizer.eos_token_id
    if kind=="structural":
        candidates=[[encode(tokenizer,{**r,"chosen":t}) for t in alternatives(r).values()] for r in rows]
        # Mine negatives without retaining all activation graphs. Recompute the
        # selected negative with gradients. Mining uses deterministic eval mode.
        was_training=model.training
        model.eval()
        try:
            with torch.no_grad():
                selected=[]
                for options in candidates:
                    losses=completion_nll(model,torch,options,pad,device)
                    if not torch.isfinite(losses).all():raise RuntimeError("Nonfinite mining score")
                    selected.append(options[int(losses.argmin().item())])
        finally:model.train(was_training)
        positive=completion_nll(model,torch,[encode(tokenizer,r) for r in rows],pad,device)
        negative=completion_nll(model,torch,selected,pad,device)[:,None]
        loss,sft,contrast=structural_loss(torch,positive,negative,torch.ones_like(negative,dtype=torch.bool))
        return loss,{"sft":sft,"contrast":contrast}
    if kind not in ("legacy","bilingual"):raise ValueError("Unknown batch type")
    p,n=zip(*(pair_encodings(tokenizer,r) for r in rows))
    positive=completion_nll(model,torch,p,pad,device)
    negative=completion_nll(model,torch,n,pad,device)
    if kind=="bilingual":
        if [(r["language"],r["sign"]) for r in rows]!=[("en",1),("en",-1),("fr",1),("fr",-1)]:
            raise ValueError("Broken bilingual group")
        loss,sft,contrast,consistency=bilingual_loss(torch,positive.reshape(1,2,2),negative.reshape(1,2,2))
        return loss,{"sft":sft,"contrast":contrast,"consistency":consistency}
    loss,sft,contrast=contrast_objective(torch,positive,negative)
    return loss,{"sft":sft,"contrast":contrast}


def train(provider,*,device,checkpoint,select,max_steps=None):
    """Callbacks must durably save weights and audit development evaluations."""
    if not callable(checkpoint) or not callable(select):raise ValueError("Required safety callbacks")
    batches,manifest=schedule()
    planned=len(batches)
    if max_steps is not None and (type(max_steps) is not int or not 1<=max_steps<=planned):
        raise ValueError("Invalid step budget")
    planned=planned if max_steps is None else max_steps
    torch=provider.torch
    device=check_device(torch,device)
    model=provider.model
    if any(p.device.type!="cpu" for p in model.parameters()):raise ValueError("Expected CPU base")
    torch.manual_seed(SEED)
    adapters=attach(model,torch)
    model.to(device)
    adapters={n:p for n,p in model.named_parameters() if p.requires_grad}
    frozen={n:p for n,p in model.named_parameters() if not p.requires_grad}
    base=tensor_digest(frozen)
    initial=tensor_digest(adapters)
    optimizer=torch.optim.AdamW(list(adapters.values()),lr=LR,foreach=False,fused=False)
    history=[]
    model.train()
    try:
        for step,(kind,rows) in enumerate(batches[:planned],1):
            optimizer.zero_grad(set_to_none=True)
            loss,parts=batch_loss(provider,kind,rows,device)
            if not torch.isfinite(loss):raise RuntimeError("Nonfinite V4 loss")
            loss.backward()
            torch.nn.utils.clip_grad_norm_(list(adapters.values()),1.,error_if_nonfinite=True)
            optimizer.step()
            history.append({"step":step,"kind":kind,"loss":float(loss.detach()),
                            **{k:float(v.detach()) for k,v in parts.items()}})
            if step%16==0 or step==planned:
                model.eval()
                pin=checkpoint(step,adapters)
                if not isinstance(pin,str) or len(pin)!=64:raise ValueError("Missing checkpoint digest")
                stop=select(step,pin) if step%32==0 or step==planned else False
                if type(stop) is not bool:raise ValueError("Invalid selector decision")
                if stop:break
                model.train()
    finally:model.eval()
    final=tensor_digest(adapters)
    if tensor_digest(frozen)!=base or final==initial:raise RuntimeError("Weight integrity failure")
    return adapters,{**manifest,"planned_steps":planned,"completed_steps":len(history),
                     "examples_processed":len(history)*BATCH,"learning_rate":LR,
                     "base_unchanged":True,"base_sha256":base,"adapter_before_sha256":initial,
                     "adapter_after_sha256":final,"history":history,"device":device,
                     "early_stopped":len(history)<planned,"automatic_promotion":False}
