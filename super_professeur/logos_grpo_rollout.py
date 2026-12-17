"""Experimental on-policy GRPO-style rollout for a local causal LM.
One update per rollout, no downloads, no automatic training or promotion.
Caller supplies a fixed independent reference model and trusted reward grader.
"""
from .logos_neural_integration import completion_logprobs, policy_update
from .logos_neural_optimization import verified_rewards
from .logos_policy_optimization import PilotGuard

def rollout_step(model, reference, tokenizer, optimizer, guard, prompt, expected, grader,
                 *, group_size=4, max_new_tokens=64, allow_training=False):
    if allow_training is not True:
        raise PermissionError("explicit training approval required")
    if not isinstance(guard,PilotGuard) or guard.remaining_seconds()<=0:
        raise ValueError("active pilot guard required")
    if guard.steps>=guard.budget.steps:
        raise TimeoutError("pilot step budget exhausted")
    if type(group_size) is not int or not 2<=group_size<=8 or type(max_new_tokens) is not int or not 1<=max_new_tokens<=256:
        raise ValueError("invalid rollout limits")
    if not isinstance(prompt,str) or not 1<=len(prompt.strip())<=8000:
        raise ValueError("invalid prompt")
    if model is reference:
        raise ValueError("independent frozen reference required")
    import torch
    if any(p.requires_grad for p in reference.parameters()):
        raise ValueError("reference must be frozen")
    model_storage={p.untyped_storage().data_ptr() for p in model.parameters() if p.numel()}
    if any(p.numel() and p.untyped_storage().data_ptr() in model_storage for p in reference.parameters()):
        raise ValueError("reference shares policy parameter storage")
    device=next(model.parameters()).device
    ref_device=next(reference.parameters()).device
    if device!=ref_device:
        raise ValueError("reference and policy must share device")
    eos=tokenizer.eos_token_id
    if type(eos) is not int or eos<0:
        raise ValueError("single EOS token required")
    pad=tokenizer.pad_token_id
    if pad is None:
        pad=eos
    ids=tokenizer.apply_chat_template([{"role":"user","content":prompt}],
        tokenize=True,add_generation_prompt=True,return_tensors="pt").to(device)
    if ids.ndim!=2 or ids.shape[0]!=1 or not 1<=ids.shape[1]<=2048:
        raise ValueError("invalid prompt token length")
    prefix=ids.shape[1]
    prior=model.training
    ref_prior=reference.training
    model.eval()
    reference.eval()
    try:
        with torch.no_grad():
            # Sample directly from the policy distribution, without top-k/top-p filtering.
            seq=model.generate(input_ids=ids,attention_mask=torch.ones_like(ids),
                do_sample=True,temperature=1.0,top_k=0,top_p=1.0,
                repetition_penalty=1.0,num_beams=1,num_return_sequences=group_size,
                max_new_tokens=max_new_tokens,eos_token_id=eos,pad_token_id=pad)
            if seq.ndim!=2 or seq.shape[0]!=group_size or not prefix<seq.shape[1]<=prefix+max_new_tokens:
                raise ValueError("invalid generated batch")
            if not torch.equal(seq[:,:prefix],ids.expand(group_size,-1)):
                raise ValueError("prompt mismatch")
            tail=seq[:,prefix:]
            # Include first EOS in the objective, ignore all subsequent padding.
            ended=tail.eq(eos).long().cumsum(dim=1)
            active=(ended==0) | (tail.eq(eos) & (ended==1))
            active=active & (torch.cat([torch.zeros_like(ended[:,:1]),ended[:,:-1]],dim=1)==0)
            completion=torch.zeros_like(seq,dtype=torch.bool)
            completion[:,prefix:]=active
            attention=torch.ones_like(seq)
            attention[:,prefix:]=active.to(attention.dtype)
            answers=[tokenizer.decode(row[mask].tolist(),skip_special_tokens=True)
                     for row,mask in zip(tail,active)]
            rewards=verified_rewards(answers,expected,grader)
            if len(set(rewards))==1:
                return {"status":"no_relative_reward_signal","rewards":rewards,"updated":False}
            old,_=completion_logprobs(model,seq,attention,completion)
            ref,_=completion_logprobs(reference,seq,attention,completion)
        if guard.remaining_seconds()<=0:
            raise TimeoutError("pilot expired during rollout")
        # Keep dropout disabled for consistent old/current likelihoods; autograd remains active.
        result=policy_update(model,optimizer,guard,seq,attention,completion,
            old.detach(),ref.detach(),rewards,allow_training=True)
        return {"status":"experimental_update","updated":True,"rewards":rewards,
                "answers":answers,**result}
    finally:
        model.train(prior)
        reference.train(ref_prior)
