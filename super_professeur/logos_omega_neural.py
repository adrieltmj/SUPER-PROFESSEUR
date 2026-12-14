"""Optional PEFT LoRA SFT runner, with strict budgets and experimental outputs.

Explicit invocation only. No GPU provisioning, no automatic download, no
automatic model promotion. A tiny random-model test proves mechanics only.
"""
import hashlib
import json
from pathlib import Path
from .logos_omega_system import neural_plan
from .sapiens_training import encode

def parameter_digest(parameters):
    import torch
    h=hashlib.sha256()
    for name,p in sorted(parameters.items()):
        t=p.detach().cpu().contiguous()
        h.update(name.encode()+b"\0"+str(t.dtype).encode()+b"\0"+str(tuple(t.shape)).encode()+b"\0")
        h.update(t.view(torch.uint8).numpy().tobytes())
    return h.hexdigest()

def train(student,selection,plan,output,*,confirm_training=False):
    if confirm_training is not True:
        raise ValueError("Explicit training authorization required")
    if (student.name,student.revision)!=(plan["model"],plan["revision"]):
        raise ValueError("Student identity mismatch")
    verified=neural_plan(selection,model=plan["model"],revision=plan["revision"],license=plan["license"],
                         epochs=plan["epochs"],rank=plan["rank"],learning_rate=plan["learning_rate"],
                         token_budget=plan["token_budget"],tokenizer=student.tokenizer)
    if plan!=verified:
        raise ValueError("Recomputed neural plan mismatch")
    import torch
    from peft import LoraConfig,TaskType,get_peft_model
    from peft.utils import get_peft_model_state_dict
    root=Path(output)
    root.mkdir(parents=True,exist_ok=False)
    torch.manual_seed(20261213)
    model=student.model
    if hasattr(model,"peft_config"):
        raise ValueError("Fresh base required; resume must use a separate verified workflow")
    model=get_peft_model(model,LoraConfig(task_type=TaskType.CAUSAL_LM,r=plan["rank"],
                    lora_alpha=plan["alpha"],lora_dropout=0.0,bias="none",target_modules=["q_proj","v_proj"]))
    params={n:p for n,p in model.named_parameters() if p.requires_grad}
    frozen={n:p for n,p in model.named_parameters() if not p.requires_grad}
    if not params or not frozen or any("lora_" not in n for n in params):
        raise RuntimeError("Unexpected trainable weights")
    base_before=parameter_digest(frozen)
    adapter_before=parameter_digest(get_peft_model_state_dict(model))
    optimizer=torch.optim.AdamW(list(params.values()),lr=plan["learning_rate"])
    rows=selection["rows"]
    encoded=[encode(student.tokenizer,r) for r in rows]
    pad=student.tokenizer.pad_token_id
    if pad is None:
        pad=student.tokenizer.eos_token_id
    device=next(model.parameters()).device
    steps=0;losses=[]
    model.train()
    try:
        for _ in range(plan["epochs"]):
            for offset in range(0,len(encoded),4):
                batch=encoded[offset:offset+4]
                length=max(len(x) for x,y in batch)
                inputs=torch.tensor([x+[pad]*(length-len(x)) for x,y in batch],device=device)
                labels=torch.tensor([y+[-100]*(length-len(y)) for x,y in batch],device=device)
                masks=torch.tensor([[1]*len(x)+[0]*(length-len(x)) for x,y in batch],device=device)
                optimizer.zero_grad(set_to_none=True)
                loss=model(input_ids=inputs,attention_mask=masks,labels=labels,use_cache=False).loss
                if not torch.isfinite(loss):
                    raise RuntimeError("Nonfinite loss")
                loss.backward()
                torch.nn.utils.clip_grad_norm_(list(params.values()),1.0,error_if_nonfinite=True)
                optimizer.step()
                losses.append(float(loss.detach()))
                steps+=1
    finally:
        model.eval()
    base_after=parameter_digest(frozen)
    adapter_after=parameter_digest(get_peft_model_state_dict(model))
    if base_before!=base_after or adapter_before==adapter_after:
        raise RuntimeError("Parameter integrity failure")
    model.save_pretrained(str(root/"adapter"),safe_serialization=True)
    files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (root/"adapter").iterdir() if p.is_file()}
    report={"plan":plan,"optimizer_steps":steps,"losses":losses,
            "base_before_sha256":base_before,"base_after_sha256":base_after,
            "adapter_before_sha256":adapter_before,"adapter_after_sha256":adapter_after,
            "adapter_files":files,"trainable_parameters":sum(p.numel() for p in params.values()),
            "training_performed":True,"evaluation_performed":False,
            "base_unchanged":True,"automatic_promotion":False,"experimental":True}
    with (root/"training.json").open("x",encoding="utf-8") as f:
        json.dump(report,f,indent=2)
    student.model=model
    return report
