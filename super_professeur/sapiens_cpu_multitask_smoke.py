"""Small real CPU LoRA update across the unified corpus, without GPU rental."""
import argparse
import json
import math
from pathlib import Path
import time
from .sapiens_unified import build
from .sapiens_multitask_gpu import configuration,audit,load_tokenizer
from .sapiens_gpu_training import save_checkpoint,verify_checkpoint,write_json
from .sapiens_training import tensor_digest
from .science import digest

def select(rows,encoded):
    seen=set();result=[]
    if len(rows)!=len(encoded):raise ValueError("Encoding count mismatch")
    for row,pair in zip(rows,encoded):
        if row["source"] not in seen:
            seen.add(row["source"]);result.append((row["id"],pair))
    if seen!={"indexed","universal","advanced","deep"}:raise ValueError("Missing source")
    return result

def run(root,*,allow_compute=False,allow_download=False):
    if allow_compute is not True:raise ValueError("Explicit CPU compute authorization required")
    import torch
    import transformers
    import peft
    from transformers import AutoModelForCausalLM
    from peft import LoraConfig,get_peft_model,PeftModel
    torch.set_num_threads(2)
    torch.manual_seed(20261215)
    config=configuration("lora",1,4)|{"version":"unified-cpu-smoke-v1","precision":"float32","device":"cpu"}
    root=Path(root);root.mkdir(exist_ok=False)
    rows,_,manifest=build()
    tokenizer,options=load_tokenizer(config,allow_download)
    encoded,token_report=audit(tokenizer,rows,config)
    selected=select(rows["train"],encoded)
    base=AutoModelForCausalLM.from_pretrained(config["model"],**options,use_safetensors=True,torch_dtype=torch.float32)
    model=get_peft_model(base,LoraConfig(r=config["rank"],lora_alpha=config["alpha"],lora_dropout=0.0,target_modules=["q_proj","v_proj"],bias="none",task_type="CAUSAL_LM"))
    params={n:p for n,p in model.named_parameters() if p.requires_grad}
    if not params or any("lora_" not in n for n in params):raise RuntimeError("Unexpected trainable parameters")
    frozen={n:p for n,p in model.named_parameters() if not p.requires_grad}
    before=tensor_digest(params);frozen_before=tensor_digest(frozen)
    pairs=[pair for _,pair in selected];length=max(len(x) for x,y in pairs)
    pad=tokenizer.pad_token_id
    x=torch.tensor([a+[pad]*(length-len(a)) for a,b in pairs])
    y=torch.tensor([b+[-100]*(length-len(b)) for a,b in pairs])
    mask=torch.tensor([[1]*len(a)+[0]*(length-len(a)) for a,b in pairs])
    optimizer=torch.optim.SGD(list(params.values()),lr=config["learning_rate"],momentum=0)
    model.train();optimizer.zero_grad(set_to_none=True)
    start=time.monotonic()
    loss=model(input_ids=x,labels=y,attention_mask=mask,use_cache=False).loss
    if not torch.isfinite(loss):raise RuntimeError("Nonfinite loss")
    loss.backward()
    torch.nn.utils.clip_grad_norm_(list(params.values()),1.0,error_if_nonfinite=True)
    optimizer.step();elapsed=time.monotonic()-start
    after=tensor_digest(params)
    if before==after or frozen_before!=tensor_digest(frozen):raise RuntimeError("Parameter integrity failure")
    losses=[float(loss.detach())]
    environment={"torch":str(torch.__version__),"transformers":transformers.__version__,"peft":peft.__version__,"device":"cpu"}
    corpus=digest(selected)
    checkpoint=save_checkpoint(root,1,model,config,corpus,losses,environment)
    verify_checkpoint(checkpoint,config,corpus,environment)
    count=sum(p.numel() for p in params.values())
    del loss,optimizer,params,frozen,model,base
    restored_base=AutoModelForCausalLM.from_pretrained(config["model"],**options,use_safetensors=True,torch_dtype=torch.float32)
    restored=PeftModel.from_pretrained(restored_base,checkpoint,is_trainable=True)
    if tensor_digest({n:p for n,p in restored.named_parameters() if p.requires_grad})!=after:
        raise RuntimeError("Reloaded adapter differs")
    report={"version":"unified-cpu-smoke-v1","configuration":config,"environment":environment,
            "corpus_sha256":manifest["corpus_sha256"],"token_audit":token_report,
            "selected_training_ids":[i for i,_ in selected],"examples":4,"optimizer_steps":1,
            "loss":losses[0],"step_seconds":elapsed,"trainable_parameters":count,
            "adapter_before_sha256":before,"adapter_after_sha256":after,"base_unchanged":True,
            "checkpoint_reload_verified":True,"cpu_smoke_test_passed":True,
            "training_performed":True,"full_training_performed":False,"gpu_executed":False,
            "quality_certified":False,"automatic_promotion":False}
    write_json(root/"smoke.json",report)
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--allow-compute",action="store_true")
    p.add_argument("--allow-download",action="store_true")
    a=p.parse_args()
    print(json.dumps(run(a.output,allow_compute=a.allow_compute,allow_download=a.allow_download),indent=2,ensure_ascii=False))

if __name__=="__main__":main()
