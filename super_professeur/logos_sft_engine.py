"""Opt-in offline SFT pilot for local Hugging Face causal LM checkpoints.
No downloads, remote code, automatic promotion or in-place checkpoint mutation.
Requires operator-installed torch, transformers and safetensors.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import tempfile
import os

def encode_example(tokenizer, record, max_tokens):
    messages=record["messages"]
    if len(messages)!=2 or [m["role"] for m in messages]!=["user","assistant"]:
        raise ValueError("expected user/assistant pair")
    prefix=tokenizer.apply_chat_template(messages[:1],tokenize=True,add_generation_prompt=True)
    full=tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=False)
    if full[:len(prefix)]!=prefix or len(full)<=len(prefix) or len(full)>max_tokens:
        raise ValueError("incompatible template or sequence length; no silent truncation")
    return full,[-100]*len(prefix)+full[len(prefix):]

def train(model_dir, data_path, output_dir, *, expected_sha256, steps=8, max_tokens=512,
          learning_rate=1e-5, device="cpu", allow_training=False):
    if allow_training is not True:
        raise PermissionError("explicit training authorization required")
    if type(steps) is not int or not 1<=steps<=100 or not 32<=max_tokens<=2048:
        raise ValueError("invalid pilot budget")
    if not math.isfinite(learning_rate) or not 0<learning_rate<=1e-4 or device not in {"cpu","cuda"}:
        raise ValueError("invalid optimizer or device")
    model_dir=Path(model_dir).resolve(strict=True)
    output=Path(output_dir).resolve()
    if output.exists() or output==model_dir or model_dir in output.parents or output in model_dir.parents:
        raise ValueError("candidate output must be new and separate from base")
    data=Path(data_path)
    if data.stat().st_size>16_000_000:
        raise ValueError("pilot corpus too large")
    raw=data.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected_sha256:
        raise ValueError("corpus checksum mismatch")
    records=json.loads(raw)
    if not isinstance(records,list) or not steps<=len(records)<=10000:
        raise ValueError("insufficient or oversized corpus")
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    if device=="cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA unavailable")
    torch.manual_seed(42)
    tokenizer=AutoTokenizer.from_pretrained(str(model_dir),local_files_only=True,trust_remote_code=False)
    encoded=[encode_example(tokenizer,r,max_tokens) for r in records[:steps]]
    model=AutoModelForCausalLM.from_pretrained(str(model_dir),local_files_only=True,
            trust_remote_code=False,use_safetensors=True).to(device)
    model.train()
    model.config.use_cache=False
    if hasattr(model,"gradient_checkpointing_enable"):
        model.gradient_checkpointing_enable()
    optimizer=torch.optim.AdamW(model.parameters(),lr=learning_rate)
    losses=[]
    for ids,labels in encoded:
        optimizer.zero_grad(set_to_none=True)
        x=torch.tensor([ids],dtype=torch.long,device=device)
        y=torch.tensor([labels],dtype=torch.long,device=device)
        loss=model(input_ids=x,labels=y).loss
        if not torch.isfinite(loss).item():
            raise FloatingPointError("nonfinite loss")
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(),1.0,error_if_nonfinite=True)
        optimizer.step()
        losses.append(float(loss.detach().cpu()))
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent,prefix=".logos-pilot-") as tmp:
        candidate=Path(tmp)/"candidate"
        model.save_pretrained(candidate,safe_serialization=True)
        tokenizer.save_pretrained(candidate)
        report={"steps":steps,"losses":losses,"corpus_sha256":expected_sha256,
                "device":device,"base":str(model_dir),"seed":42,
                "qualified":False,"automatic_release":False}
        (candidate/"pilot_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        if output.exists():
            raise FileExistsError(output)
        os.rename(candidate,output)
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("model_dir")
    p.add_argument("data_path")
    p.add_argument("output_dir")
    p.add_argument("--expected-sha256",required=True)
    p.add_argument("--steps",type=int,default=8)
    p.add_argument("--max-tokens",type=int,default=512)
    p.add_argument("--device",choices=["cpu","cuda"],default="cpu")
    p.add_argument("--allow-training",action="store_true")
    a=p.parse_args()
    print(json.dumps(train(a.model_dir,a.data_path,a.output_dir,expected_sha256=a.expected_sha256,
        steps=a.steps,max_tokens=a.max_tokens,device=a.device,allow_training=a.allow_training),indent=2))

if __name__=="__main__":
    main()
