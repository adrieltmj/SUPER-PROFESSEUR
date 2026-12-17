"""Bounded SFT adapter pilot. Requires locally installed torch, transformers, peft.
Never downloads models, merges adapters into base, or starts cloud resources.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import tempfile
from .logos_sft_engine import encode_example
from .logos_neural_integration import configure_adapter, checkpoint_inventory
from .logos_policy_optimization import PilotBudget, PilotGuard

def train_adapter(base_dir, data_path, output_dir, *, base_manifest, corpus_sha256,
                  targets, steps=4, seconds=600, rank=8, max_tokens=512,
                  learning_rate=1e-4, device="cpu", allow_training=False):
    guard=PilotGuard(PilotBudget(steps,seconds),allow_training=allow_training)
    if device not in {"cpu","cuda"} or not 32<=max_tokens<=2048 or not math.isfinite(learning_rate) or not 0<learning_rate<=.001:
        raise ValueError("invalid pilot settings")
    base=Path(base_dir).resolve(strict=True)
    output=Path(output_dir).resolve()
    if output.exists() or output==base or base in output.parents or output in base.parents:
        raise ValueError("new separate output required")
    checkpoint_inventory(base,base_manifest)
    # Require all regular base files to be declared, not merely a subset.
    files={str(p.relative_to(base)) for p in base.rglob("*") if p.is_file()}
    if files!=set(base_manifest):
        raise ValueError("incomplete base manifest")
    path=Path(data_path)
    if path.stat().st_size>16_000_000:
        raise ValueError("corpus too large")
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=corpus_sha256:
        raise ValueError("corpus checksum mismatch")
    records=json.loads(raw)
    if not isinstance(records,list) or not steps<=len(records)<=10000:
        raise ValueError("invalid pilot corpus")
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from peft import PeftModel
    if device=="cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA unavailable")
    torch.manual_seed(42)
    tok=AutoTokenizer.from_pretrained(str(base),local_files_only=True,trust_remote_code=False)
    examples=[encode_example(tok,r,max_tokens) for r in records[:steps]]
    def load_base():
        return AutoModelForCausalLM.from_pretrained(str(base),local_files_only=True,
            trust_remote_code=False,use_safetensors=True).to(device)
    model,counts=configure_adapter(load_base(),targets,rank=rank,alpha=2*rank)
    model.config.use_cache=False
    model.train()
    params=[p for p in model.parameters() if p.requires_grad]
    opt=torch.optim.AdamW(params,lr=learning_rate)
    losses=[]
    for ids,labels in examples:
        guard.before_step()
        opt.zero_grad(set_to_none=True)
        x=torch.tensor([ids],device=device,dtype=torch.long)
        y=torch.tensor([labels],device=device,dtype=torch.long)
        loss=model(input_ids=x,labels=y).loss
        if not torch.isfinite(loss).item():
            raise FloatingPointError("nonfinite loss")
        loss.backward()
        torch.nn.utils.clip_grad_norm_(params,1.0,error_if_nonfinite=True)
        if guard.remaining_seconds()<=0:
            raise TimeoutError("pilot expired")
        opt.step()
        losses.append(float(loss.detach().cpu()))
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent,prefix=".logos-lora-") as tmp:
        candidate=Path(tmp)/"adapter"
        model.eval()
        probe=torch.tensor([examples[0][0][:32]],device=device,dtype=torch.long)
        with torch.no_grad():
            expected=model(input_ids=probe).logits.float().cpu()
        model.save_pretrained(candidate,safe_serialization=True)
        del opt,params,model,loss
        if device=="cuda":
            torch.cuda.empty_cache()
        if guard.remaining_seconds()<=0:
            raise TimeoutError("pilot expired before restore")
        restored=PeftModel.from_pretrained(load_base(),str(candidate),
            is_trainable=False,local_files_only=True).eval()
        with torch.no_grad():
            actual=restored(input_ids=probe).logits.float().cpu()
        if not torch.allclose(expected,actual,rtol=1e-4,atol=1e-5):
            raise RuntimeError("adapter restore mismatch")
        checkpoint_inventory(base,base_manifest)
        if guard.remaining_seconds()<=0:
            raise TimeoutError("pilot expired before export")
        report=dict(steps=steps,losses=losses,corpus_sha256=corpus_sha256,
                    base_manifest=base_manifest,adapter_roundtrip=True,
                    optimizer_state_restored=False,qualified=False,**counts)
        (candidate/"pilot_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        if output.exists():
            raise FileExistsError(output)
        os.rename(candidate,output)
    return report
