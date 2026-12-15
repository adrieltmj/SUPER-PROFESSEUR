"""Experimental V3 supervised + contrastive objective.

No model download, training or promotion on import. Only canonical train rows
may reach the optimizer. CUDA is explicit and must pass resource checks.
"""
import math
import random

from .sapiens_curriculum_v3 import generate, validate
from .sapiens_training import attach, encode, tensor_digest, SEED, BATCH

LR = 0.0003
MARGIN = 0.5
CONTRAST_WEIGHT = 0.25


def pair_encodings(tokenizer, row):
    positive = encode(tokenizer, row)
    negative = encode(tokenizer, {**row, "chosen":row["rejected"]})
    if positive == negative:
        raise ValueError("Tokenizer collapsed the contrast")
    return positive, negative


def contrast_objective(torch, chosen_nll, rejected_nll):
    """Mean token NLL for each completion; prefer chosen by a fixed margin."""
    if chosen_nll.ndim!=1 or chosen_nll.shape!=rejected_nll.shape or not chosen_nll.numel():
        raise ValueError("Expected matching nonempty per-example losses")
    if not torch.isfinite(chosen_nll).all() or not torch.isfinite(rejected_nll).all():
        raise ValueError("Nonfinite completion loss")
    supervised=chosen_nll.mean()
    contrast=torch.relu(MARGIN+chosen_nll-rejected_nll).mean()
    return supervised+CONTRAST_WEIGHT*contrast,supervised,contrast


def completion_nll(model, torch, batch, pad, device):
    length=max(len(x) for x,_ in batch)
    inputs=torch.tensor([x+[pad]*(length-len(x)) for x,_ in batch],device=device)
    labels=torch.tensor([y+[-100]*(length-len(y)) for _,y in batch],device=device)
    attention=torch.tensor([[1]*len(x)+[0]*(length-len(x)) for x,_ in batch],device=device)
    logits=model(input_ids=inputs,attention_mask=attention,use_cache=False).logits
    targets=labels[:,1:]
    mask=targets.ne(-100)
    if not mask.any(dim=1).all():
        raise ValueError("Missing completion targets")
    losses=torch.nn.functional.cross_entropy(
        logits[:,:-1,:].float().transpose(1,2),targets,
        reduction="none",ignore_index=-100)
    return (losses*mask).sum(dim=1)/mask.sum(dim=1)


def canonical_train(rows):
    splits=generate()
    manifest=validate(splits)
    if rows!=splits["train"]:
        raise ValueError("Only the exact V3 training corpus is permitted")
    return manifest


def train(cpu, rows, *, max_steps=None, device="cpu", checkpoint=None, resume=None, resume_checkpoint=None):
    if checkpoint is not None and not callable(checkpoint):
        raise ValueError("Checkpoint callback must be callable")
    if resume_checkpoint is not None and not callable(resume_checkpoint):
        raise ValueError("Resume checkpoint callback must be callable")
    if resume is not None and (not isinstance(resume,tuple) or len(resume)!=2):
        raise ValueError("Resume requires path and trusted manifest pin")
    manifest=canonical_train(rows)
    planned=math.ceil(len(rows)/BATCH)
    if max_steps is not None and (type(max_steps) is not int or not 1<=max_steps<=planned):
        raise ValueError("Invalid step budget")
    steps=planned if max_steps is None else max_steps
    torch=cpu.torch
    torch.manual_seed(SEED)
    model=cpu.model
    from .sapiens_v3_device import check_device
    device=check_device(torch,device)
    if any(p.device.type!="cpu" for p in model.parameters()):
        raise ValueError("Attach adapters to an unmodified CPU model first")
    adapters=attach(model,torch)
    model.to(device)
    # Refresh parameter references after the device move, before the optimizer.
    adapters={n:p for n,p in model.named_parameters() if p.requires_grad}
    frozen={n:p for n,p in model.named_parameters() if not p.requires_grad}
    base_before=tensor_digest(frozen)
    adapter_before=tensor_digest(adapters)
    optimizer=torch.optim.AdamW(list(adapters.values()),lr=LR,foreach=False,fused=False)
    from .sapiens_v3_resume import configuration, restore
    config=configuration(torch,device,manifest["corpus_sha256"],base_before,planned)
    encoded=[pair_encodings(cpu.tokenizer,r) for r in rows]
    order=list(range(len(rows)))
    random.Random(SEED).shuffle(order)
    pad=cpu.tokenizer.pad_token_id
    if pad is None:pad=cpu.tokenizer.eos_token_id
    history=[]
    if resume is not None:
        history,original_sha=restore(*resume,torch,adapters,optimizer,config)
        if original_sha!=adapter_before:
            raise ValueError("Initial adapter digest differs from deterministic initialization")
        if len(history)>=steps:
            raise ValueError("Resume target must be beyond saved step")
    resumed_from=len(history)
    model.train()
    try:
        for start in range(resumed_from*BATCH,steps*BATCH,BATCH):
            indexes=order[start:start+BATCH]
            positive,negative=zip(*(encoded[i] for i in indexes))
            optimizer.zero_grad(set_to_none=True)
            chosen=completion_nll(model,torch,positive,pad,device)
            rejected=completion_nll(model,torch,negative,pad,device)
            loss,sft,contrast=contrast_objective(torch,chosen,rejected)
            if not torch.isfinite(loss):raise RuntimeError("Nonfinite objective")
            loss.backward()
            torch.nn.utils.clip_grad_norm_(list(adapters.values()),1.0,error_if_nonfinite=True)
            optimizer.step()
            history.append({"loss":float(loss.detach()),"sft":float(sft.detach()),
                            "contrast":float(contrast.detach())})
            if checkpoint is not None and (len(history)%16==0 or len(history)==steps):
                checkpoint(len(history), adapters)
            if resume_checkpoint is not None and (len(history)%16==0 or len(history)==steps):
                resume_checkpoint(adapters,optimizer,history,config,adapter_before)
    finally:
        model.eval()
    base_after=tensor_digest(frozen)
    adapter_after=tensor_digest(adapters)
    if base_after!=base_before or adapter_after==adapter_before:
        raise RuntimeError("Parameter integrity check failed")
    return adapters,{"corpus_sha256":manifest["corpus_sha256"],"optimizer_steps":len(history),
                     "planned_steps":planned,"resumed_from_step":resumed_from,"device":device,"examples_processed":min(steps*BATCH,len(rows)),
                     "full_epoch_completed":steps==planned,"learning_rate":LR,"margin":MARGIN,
                     "contrast_weight":CONTRAST_WEIGHT,"history":history,
                     "base_before_sha256":base_before,"base_after_sha256":base_after,
                     "adapter_before_sha256":adapter_before,"adapter_after_sha256":adapter_after,
                     "base_unchanged":True,"weights_changed":True,"automatic_promotion":False}
