"""Opt-in four-source single-update CUDA smoke test, not a quality benchmark."""
import argparse
import json
import math
from pathlib import Path
import shutil
import time
from .sapiens_unified import build
from .sapiens_multitask_gpu import configuration,audit,load_tokenizer
from .sapiens_gpu_training import train_epoch,save_checkpoint,verify_checkpoint,write_json
from .sapiens_training import tensor_digest
from .science import digest

def pick(rows,encoded):
    seen=set();selected=[]
    for row,item in zip(rows,encoded):
        if row["source"] not in seen:
            seen.add(row["source"]);selected.append(item)
    if len(selected)!=4:raise ValueError("Four training sources required")
    return selected

def run(root,*,allow_compute=False,allow_download=False):
    if allow_compute is not True:raise ValueError("Explicit GPU smoke authorization required")
    import torch
    import transformers
    import peft
    from transformers import AutoModelForCausalLM
    from peft import LoraConfig,get_peft_model,PeftModel
    cfg=configuration("lora",1,4)
    root=Path(root)
    if not torch.cuda.is_available() or torch.cuda.device_count()!=1 or not torch.cuda.is_bf16_supported():
        raise RuntimeError("Single BF16 CUDA device required")
    if torch.cuda.mem_get_info(0)[0]<6*1024**3 or shutil.disk_usage(root.parent).free<10*1024**3:
        raise RuntimeError("Insufficient free VRAM or disk")
    root.mkdir(exist_ok=False)
    rows,_,manifest=build()
    tokenizer,options=load_tokenizer(cfg,allow_download)
    encoded,audit_report=audit(tokenizer,rows,cfg)
    subset=pick(rows["train"],encoded)
    torch.manual_seed(cfg["seed"])
    model=AutoModelForCausalLM.from_pretrained(cfg["model"],**options,use_safetensors=True,torch_dtype=torch.bfloat16,device_map={"":0})
    model=get_peft_model(model,LoraConfig(r=cfg["rank"],lora_alpha=cfg["alpha"],lora_dropout=0.0,target_modules=["q_proj","v_proj"],bias="none",task_type="CAUSAL_LM"))
    def adapter_hash(m):
        params={n:p.detach().float() for n,p in m.named_parameters() if p.requires_grad}
        if not params or any("lora_" not in n for n in params):raise RuntimeError("Unexpected trainable parameters")
        return tensor_digest(params)
    before=adapter_hash(model)
    torch.cuda.reset_peak_memory_stats(0)
    torch.cuda.synchronize();start=time.monotonic()
    losses=train_epoch(torch,model,subset,tokenizer,cfg,1)
    torch.cuda.synchronize();elapsed=time.monotonic()-start
    after=adapter_hash(model)
    if before==after or len(losses)!=1 or not all(math.isfinite(x) for x in losses):
        raise RuntimeError("Smoke update failed")
    peak=torch.cuda.max_memory_allocated(0)
    env={"torch":str(torch.__version__),"transformers":transformers.__version__,"peft":peft.__version__,"gpu":torch.cuda.get_device_name(0)}
    corpus=digest(subset)
    path=save_checkpoint(root,1,model,cfg,corpus,losses,env)
    verify_checkpoint(path,cfg,corpus,env)
    del model
    torch.cuda.empty_cache()
    base=AutoModelForCausalLM.from_pretrained(cfg["model"],**options,use_safetensors=True,torch_dtype=torch.bfloat16,device_map={"":0})
    restored=PeftModel.from_pretrained(base,path,is_trainable=True)
    if adapter_hash(restored)!=after:raise RuntimeError("Reloaded adapter mismatch")
    report={"version":"gpu-smoke-v1","configuration":cfg,"environment":env,"source_corpus_sha256":manifest["corpus_sha256"],
            "subset_sha256":corpus,"token_audit":audit_report,"examples":4,"optimizer_steps":1,"loss":losses[0],
            "step_seconds":elapsed,"peak_allocated_bytes":peak,"adapter_changed":True,"checkpoint_reload_verified":True,
            "gpu_smoke_test_passed":True,"full_training_performed":False,"quality_certified":False,"automatic_promotion":False}
    write_json(root/"smoke.json",report)
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--allow-compute",action="store_true");p.add_argument("--allow-download",action="store_true")
    a=p.parse_args()
    print(json.dumps(run(a.output,allow_compute=a.allow_compute,allow_download=a.allow_download),indent=2))

if __name__=="__main__":main()
