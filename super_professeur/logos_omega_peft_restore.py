"""Restore an experimental OMEGA adapter on a fresh disposable model.

The operator must pin the original training-report SHA-256 separately.
No pickle, remote adapter loading, implicit promotion or optimizer resume.
"""
import hashlib
import json
from pathlib import Path
import re
from .logos_omega_neural import parameter_digest

MAX_REPORT=1024*1024
MAX_ADAPTER=64*1024*1024

def read_pinned(path,sha,limit):
    p=Path(path)
    if p.is_symlink() or not p.is_file() or not 1<=p.stat().st_size<=limit:
        raise ValueError("Invalid checkpoint file")
    if not isinstance(sha,str) or not re.fullmatch("[0-9a-f]{64}",sha):
        raise ValueError("Expected pinned digest")
    data=p.read_bytes()
    if len(data)>limit or hashlib.sha256(data).hexdigest()!=sha:
        raise ValueError("Checkpoint digest mismatch")
    return data

def restore(student,root,*,report_sha256):
    root=Path(root)
    if root.is_symlink() or (root/"adapter").is_symlink():
        raise ValueError("Symlinked checkpoint directory")
    report=json.loads(read_pinned(root/"training.json",report_sha256,MAX_REPORT))
    plan=report["plan"]
    if (student.name,student.revision)!=(plan["model"],plan["revision"]):
        raise ValueError("Student identity mismatch")
    if not report.get("training_performed") or not report.get("base_unchanged") or report.get("automatic_promotion") is not False:
        raise ValueError("Invalid training evidence")
    if report["base_before_sha256"]!=report["base_after_sha256"]:
        raise ValueError("Frozen weight evidence mismatch")
    if type(plan["rank"]) is not int or plan["rank"] not in (8,16,32) or plan["alpha"]!=2*plan["rank"]:
        raise ValueError("Unsupported adapter configuration")
    if hasattr(student.model,"peft_config"):
        raise ValueError("Fresh disposable base required")
    files=report["adapter_files"]
    if not {"adapter_config.json","adapter_model.safetensors"}<=set(files) or not set(files)<={"adapter_config.json","adapter_model.safetensors","README.md"}:
        raise ValueError("Unexpected checkpoint file inventory")
    payloads={name:read_pinned(root/"adapter"/name,sha,MAX_ADAPTER if name.endswith(".safetensors") else MAX_REPORT)
              for name,sha in files.items()}
    import torch
    from safetensors.torch import load
    from peft import LoraConfig,TaskType,get_peft_model
    from peft.utils import get_peft_model_state_dict,set_peft_model_state_dict
    # Do not interpret untrusted adapter configuration or use from_pretrained.
    state=load(payloads["adapter_model.safetensors"])
    if parameter_digest(state)!=report["adapter_after_sha256"]:
        raise ValueError("Adapter tensor digest mismatch")
    model=get_peft_model(student.model,LoraConfig(task_type=TaskType.CAUSAL_LM,r=plan["rank"],
                       lora_alpha=plan["alpha"],lora_dropout=0.0,bias="none",target_modules=["q_proj","v_proj"]))
    frozen={n:p for n,p in model.named_parameters() if not p.requires_grad}
    if parameter_digest(frozen)!=report["base_after_sha256"]:
        raise ValueError("Frozen base mismatch; discard disposable model")
    target=get_peft_model_state_dict(model)
    if set(state)!=set(target) or any(state[k].shape!=target[k].shape or state[k].dtype!=target[k].dtype or not torch.isfinite(state[k]).all() for k in state):
        raise ValueError("Adapter tensor schema mismatch")
    set_peft_model_state_dict(model,state)
    if parameter_digest(get_peft_model_state_dict(model))!=report["adapter_after_sha256"]:
        raise RuntimeError("Restored tensor mismatch")
    for p in model.parameters():
        p.requires_grad_(False)
    model.eval()
    student.model=model
    return {"restored":True,"model":student.name,"revision":student.revision,
            "adapter_sha256":report["adapter_after_sha256"],"base_sha256":report["base_after_sha256"],
            "inference_only":True,"optimizer_restored":False,"automatic_promotion":False}
