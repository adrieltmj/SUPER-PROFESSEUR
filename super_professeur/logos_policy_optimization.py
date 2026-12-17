"""Experimental GRPO-style objective and pilot controls.
No automatic training, downloads, or cloud provisioning.
"""
from dataclasses import dataclass
import math
import time
from .logos_neural_optimization import group_advantages, verified_rewards

def policy_loss(logp, old_logp, ref_logp, mask, rewards, *, epsilon=.2, beta=.04):
    """Token-level clipped surrogate with sampled reverse-KL estimator.
    Inputs must be aligned completion log probabilities from the same tokenizer.
    Old/reference policies must be frozen and completions sampled by the old policy.
    """
    import torch
    if not 0<epsilon<1 or not math.isfinite(beta) or beta<0:
        raise ValueError("invalid objective coefficients")
    if logp.ndim!=2 or any(t.shape!=logp.shape for t in (old_logp,ref_logp,mask)):
        raise ValueError("incompatible tensor shapes")
    if len(rewards)!=logp.shape[0] or not 1<=logp.shape[1]<=2048:
        raise ValueError("invalid completion group")
    if mask.dtype!=torch.bool or not mask.any(dim=1).all().item():
        raise ValueError("invalid completion mask")
    if any(not torch.isfinite(t[mask]).all().item() for t in (logp,old_logp,ref_logp)):
        raise FloatingPointError("nonfinite log probabilities")
    adv=torch.tensor(group_advantages(rewards),device=logp.device,dtype=torch.float32)[:,None]
    current=torch.where(mask,logp.float(),0.)
    old=torch.where(mask,old_logp.detach().float(),0.)
    ref=torch.where(mask,ref_logp.detach().float(),0.)
    ratio=(current-old).exp()
    delta=ref-current
    kl=delta.exp()-delta-1
    objective=torch.minimum(ratio*adv,ratio.clamp(1-epsilon,1+epsilon)*adv)-beta*kl
    loss=-(objective.masked_fill(~mask,0).sum(1)/mask.sum(1)).mean()
    if not torch.isfinite(loss).item():
        raise FloatingPointError("nonfinite objective")
    return loss

def attach_lora(model, target_modules, *, rank=8, alpha=16):
    """Attach adapters only to explicitly selected existing modules."""
    if type(rank) is not int or not 1<=rank<=64 or type(alpha) is not int or not 1<=alpha<=128:
        raise ValueError("invalid adapter configuration")
    if not isinstance(target_modules,(list,tuple)) or not 1<=len(target_modules)<=32:
        raise ValueError("explicit target modules required")
    names={n for n,_ in model.named_modules()}
    if any(not isinstance(t,str) or not t or not any(n==t or n.endswith("."+t) for n in names) for t in target_modules):
        raise ValueError("unknown adapter target")
    from peft import LoraConfig, get_peft_model
    return get_peft_model(model,LoraConfig(r=rank,lora_alpha=alpha,
        target_modules=list(target_modules),lora_dropout=0.0,task_type="CAUSAL_LM"))

@dataclass(frozen=True)
class PilotBudget:
    steps: int
    seconds: float
    def __post_init__(self):
        if type(self.steps) is not int or not 1<=self.steps<=100:
            raise ValueError("invalid step budget")
        if not math.isfinite(self.seconds) or not 1<=self.seconds<=1800:
            raise ValueError("invalid time budget")

class PilotGuard:
    def __init__(self,budget,*,allow_training=False):
        if allow_training is not True:
            raise PermissionError("explicit training approval required")
        self.budget=budget
        self.started=time.monotonic()
        self.steps=0
    def before_step(self):
        if self.steps>=self.budget.steps or time.monotonic()-self.started>=self.budget.seconds:
            raise TimeoutError("pilot budget exhausted")
        self.steps+=1
    def remaining_seconds(self):
        return max(0.,self.budget.seconds-(time.monotonic()-self.started))

def validate_resume(manifest, expected):
    """Validate declared checkpoint identity before operator-controlled loading.
    Does not load or authenticate optimizer state.
    """
    keys={"base_sha256","corpus_sha256","tokenizer_sha256","adapter_sha256","step"}
    if not isinstance(manifest,dict) or set(manifest)!=keys or set(expected)!=keys:
        raise ValueError("incomplete checkpoint metadata")
    for key in keys-{"step"}:
        value=manifest[key]
        if not isinstance(value,str) or len(value)!=64 or any(c not in "0123456789abcdef" for c in value):
            raise ValueError("invalid fingerprint")
    if type(manifest["step"]) is not int or not 0<=manifest["step"]<=100:
        raise ValueError("invalid checkpoint step")
    if manifest!=expected:
        raise ValueError("checkpoint identity mismatch")
    return True
