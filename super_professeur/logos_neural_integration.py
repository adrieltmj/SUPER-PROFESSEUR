"""Experimental integration primitives. No cloud provisioning or implicit training."""
import hashlib
import math
from pathlib import Path
from .logos_policy_optimization import policy_loss, PilotGuard, attach_lora

def completion_logprobs(model, input_ids, attention_mask, completion_mask):
    import torch
    if input_ids.ndim!=2 or input_ids.shape!=attention_mask.shape or input_ids.shape!=completion_mask.shape:
        raise ValueError("unaligned sequences")
    if input_ids.shape[1]<2 or input_ids.shape[1]>4096 or completion_mask.dtype!=torch.bool:
        raise ValueError("invalid sequence or mask")
    if completion_mask[:,0].any().item() or (completion_mask & ~attention_mask.bool()).any().item():
        raise ValueError("invalid completion positions")
    mask=completion_mask[:,1:]
    if not mask.any(dim=1).all().item():
        raise ValueError("empty completion")
    output=model(input_ids=input_ids,attention_mask=attention_mask,use_cache=False)
    logits=output.logits[:,:-1,:].float()
    logp=torch.log_softmax(logits,dim=-1).gather(-1,input_ids[:,1:,None]).squeeze(-1)
    return logp,mask

def policy_update(model, optimizer, guard, input_ids, attention_mask, completion_mask,
                  old_logp, ref_logp, rewards, *, allow_training=False):
    """One real differentiable policy update on externally sampled completions.
    Caller must establish old/reference provenance and supply verified rewards.
    """
    if allow_training is not True:
        raise PermissionError("explicit training approval required")
    if not isinstance(guard,PilotGuard):
        raise ValueError("pilot guard required")
    import torch
    guard.before_step()
    optimizer.zero_grad(set_to_none=True)
    try:
        logp,mask=completion_logprobs(model,input_ids,attention_mask,completion_mask)
        loss=policy_loss(logp,old_logp,ref_logp,mask,rewards)
        loss.backward()
        params=[p for p in model.parameters() if p.requires_grad and p.grad is not None]
        if not params:
            raise RuntimeError("no trainable gradients")
        norm=torch.nn.utils.clip_grad_norm_(params,1.0,error_if_nonfinite=True)
        if guard.remaining_seconds()<=0:
            raise TimeoutError("pilot budget exhausted before update")
        optimizer.step()
        return {"loss":float(loss.detach().cpu()),"gradient_norm":float(norm.detach().cpu()),
                "step":guard.steps,"qualified":False}
    finally:
        optimizer.zero_grad(set_to_none=True)

def configure_adapter(model, targets, *, rank=8, alpha=16):
    """Explicit adapter preparation usable by SFT or policy optimization."""
    wrapped=attach_lora(model,targets,rank=rank,alpha=alpha)
    total=sum(p.numel() for p in wrapped.parameters())
    trainable=sum(p.numel() for p in wrapped.parameters() if p.requires_grad)
    if not 0<trainable<total:
        raise ValueError("expected a partially trainable adapter model")
    return wrapped,{"total_parameters":total,"trainable_parameters":trainable}

def checkpoint_inventory(directory, expected):
    """Read-only file hash verification against a trusted operator manifest."""
    root=Path(directory).resolve(strict=True)
    if not root.is_dir() or not isinstance(expected,dict) or not 1<=len(expected)<=256:
        raise ValueError("invalid checkpoint manifest")
    actual={}
    for name,digest in sorted(expected.items()):
        if not isinstance(name,str) or not name or Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("invalid manifest path")
        if not isinstance(digest,str) or len(digest)!=64 or any(c not in "0123456789abcdef" for c in digest):
            raise ValueError("invalid fingerprint")
        path=(root/name).resolve(strict=True)
        if root not in path.parents or not path.is_file():
            raise ValueError("invalid checkpoint file")
        h=hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda:stream.read(1024*1024),b""):
                h.update(block)
        actual[name]=h.hexdigest()
        if actual[name]!=digest:
            raise ValueError("checkpoint checksum mismatch: "+name)
    return {"files_verified":len(actual),"hashes":actual,"architecture_verified":False,
            "optimizer_state_restored":False,"training_authorized":False}

def pilot_readiness(*, tests_passed=False, checkpoint_verified=False, tokenizer_verified=False,
                    corpus_verified=False, baseline_measured=False, rollback_verified=False,
                    external_stop_verified=False, memory_fit_verified=False):
    flags=locals()
    missing=[k for k,v in flags.items() if v is not True]
    return {"ready_for_operator_review":not missing,"missing":missing,
            "training_authorized":False,"automatic_start":False}
