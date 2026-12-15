"""Opt-in unified SFT pilot; audit first, no automatic deployment."""
import argparse
import importlib.metadata
import json
import math
import os
from pathlib import Path
import shutil
from .science import digest
from .sapiens_unified import build,grade
from .sapiens_training import MODEL,REVISION,tensor_digest
from .sapiens_gpu_training import save_checkpoint,verify_checkpoint,train_epoch,write_json

VERSION="unified-gpu-v1"

def configuration(mode="lora",epochs=1,batch=1):
    if mode not in ("lora","qlora") or type(epochs) is not int or not 1<=epochs<=3 or type(batch) is not int or batch not in (1,2,4):
        raise ValueError("Invalid pilot configuration")
    return {"version":VERSION,"model":MODEL,"revision":REVISION,"mode":mode,"epochs":epochs,"batch":batch,
            "seed":20261215,"rank":8,"alpha":16,"learning_rate":0.01,"optimizer":"sgd_no_momentum",
            "max_length":1024,"generation_tokens":256,"precision":"bf16"}

def encode(tokenizer,row,config):
    prefix=list(tokenizer.apply_chat_template([{"role":"user","content":row["prompt"]}],tokenize=True,add_generation_prompt=True))
    completion=list(tokenizer.encode(row["completion"],add_special_tokens=False))
    if not prefix or not completion or tokenizer.eos_token_id is None:
        raise ValueError("Missing tokens or EOS")
    tail=completion+[tokenizer.eos_token_id]
    if len(prefix)+len(tail)>config["max_length"] or len(tail)>config["generation_tokens"] or len(prefix)+config["generation_tokens"]>config["max_length"]:
        raise ValueError(f"Token budget exceeded; no truncation: prompt={len(prefix)}, target={len(tail)}, context={config['max_length']}, generation={config['generation_tokens']}")
    return prefix+tail,[-100]*len(prefix)+tail

def audit(tokenizer,rows,config):
    report={};encoded=[]
    for split,items in rows.items():
        stats={}
        for row in items:
            try:
                x,y=encode(tokenizer,row,config)
            except ValueError as exc:
                raise ValueError(f"Token audit failed: split={split}, source={row['source']}, id={row.get('id','unknown')}: {exc}") from exc
            target=sum(v!=-100 for v in y)
            group=stats.setdefault(row["source"],{"examples":0,"max_prompt":0,"max_target":0,"max_total":0,"target_tokens":0})
            group["examples"]+=1;group["max_prompt"]=max(group["max_prompt"],len(x)-target)
            group["max_target"]=max(group["max_target"],target);group["max_total"]=max(group["max_total"],len(x))
            group["target_tokens"]+=target
            if split=="train":encoded.append((x,y))
        report[split]=stats
    return encoded,{"splits":report,"train_encoding_sha256":digest(encoded),"truncated_examples":0,"evaluation_used_for_gradient":False}

def paired(before,after,grader=grade):
    result={};passed=True
    for split in ("validation","transfer"):
        b,a=grader(split,before[split]),grader(split,after[split])
        left={r["id"]:r["correct"] for r in b["records"]}
        right={r["id"]:r["correct"] for r in a["records"]}
        if left.keys()!=right.keys():raise ValueError("Unpaired evaluation")
        lost=sum(left[k] and not right[k] for k in left)
        source_gates={k:a["sources"][k]["correct"]>=b["sources"][k]["correct"] and 4*a["sources"][k]["correct"]>=3*a["sources"][k]["total"] for k in b["sources"]}
        gate=not lost and all(source_gates.values()) and a["correct"]>=b["correct"]
        passed=passed and gate
        result[split]={"before":b["correct"],"after":a["correct"],"total":a["total"],"lost_cases":lost,
                       "sources_before":b["sources"],"sources_after":a["sources"],"source_gates":source_gates,"passed":gate}
    return {"splits":result,"internal_gate_passed":passed,"external_quality_gate_passed":False,"automatic_promotion":False}

def responses(torch,model,tokenizer,rows,config):
    model.eval();out=[]
    with torch.inference_mode():
        for row in rows:
            ids=tokenizer.apply_chat_template([{"role":"user","content":row["prompt"]}],tokenize=True,add_generation_prompt=True)
            x=torch.tensor([ids],device="cuda:0")
            generated=model.generate(input_ids=x,attention_mask=torch.ones_like(x),max_new_tokens=config["generation_tokens"],do_sample=False,pad_token_id=tokenizer.pad_token_id)
            out.append({"id":row["id"],"output":tokenizer.decode(generated[0,len(ids):],skip_special_tokens=True)})
    return out

def read_json(path,limit=16*1024*1024):
    with Path(path).open("rb") as f:raw=f.read(limit+1)
    if len(raw)>limit:raise ValueError("Artifact exceeds limit")
    return json.loads(raw)

def load_tokenizer(config,allow_download):
    os.environ["HF_HUB_DISABLE_TELEMETRY"]="1"
    os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"]="1"
    try:
        import jinja2
    except ImportError as exc:
        raise RuntimeError("Install requirements-tokenizer.txt before applying chat templates") from exc
    from transformers import AutoTokenizer
    options={"revision":config["revision"],"trust_remote_code":False,"local_files_only":not allow_download,"token":False}
    tokenizer=AutoTokenizer.from_pretrained(config["model"],**options)
    if tokenizer.pad_token_id is None:tokenizer.pad_token_id=tokenizer.eos_token_id
    if tokenizer.pad_token_id is None:raise ValueError("Missing padding token")
    return tokenizer,options

def audit_only(config,allow_download=False):
    rows,_,manifest=build()
    tokenizer,_=load_tokenizer(config,allow_download)
    _,report=audit(tokenizer,rows,config)
    return {"configuration":config,"corpus":manifest,"token_audit":report,
            "optimizer_steps":math.ceil(len(rows["train"])/config["batch"])*config["epochs"],"training_performed":False}

def run(config,root,*,allow_training=False,allow_download=False,resume=None):
    if allow_training is not True:raise ValueError("Explicit training authorization required")
    import torch
    import transformers
    import peft
    from transformers import AutoModelForCausalLM,BitsAndBytesConfig
    from peft import LoraConfig,get_peft_model,PeftModel,prepare_model_for_kbit_training
    root=Path(root)
    if not torch.cuda.is_available() or torch.cuda.device_count()!=1 or not torch.cuda.is_bf16_supported():
        raise RuntimeError("Exactly one BF16-capable CUDA device required")
    free,total=torch.cuda.mem_get_info(0)
    if free<6*1024**3:raise RuntimeError("At least 6 GiB free VRAM required")
    if not root.parent.is_dir() or shutil.disk_usage(root.parent).free<10*1024**3:
        raise RuntimeError("Existing parent volume with 10 GiB free required")
    if resume is None:
        root.mkdir(exist_ok=False)
    elif type(resume) is not int or not 1<=resume<=config["epochs"] or not root.is_dir() or (root/"report.json").exists():
        raise ValueError("Invalid resume")
    environment={"torch":str(torch.__version__),"transformers":transformers.__version__,"peft":peft.__version__,
                 "cuda":torch.version.cuda,"gpu":torch.cuda.get_device_name(0),"dtype":"bf16",
                 "accelerate":importlib.metadata.version("accelerate"),"safetensors":importlib.metadata.version("safetensors")}
    rows,_,manifest=build()
    tokenizer,options=load_tokenizer(config,allow_download)
    encoded,token_audit=audit(tokenizer,rows,config)
    load={**options,"use_safetensors":True,"torch_dtype":torch.bfloat16,"device_map":{"":0}}
    if config["mode"]=="qlora":
        import bitsandbytes
        environment["bitsandbytes"]=bitsandbytes.__version__
        load["quantization_config"]=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=torch.bfloat16)
    model=AutoModelForCausalLM.from_pretrained(config["model"],**load)
    if config["max_length"]>getattr(model.config,"max_position_embeddings",0):
        raise ValueError("Model context too short")
    identity={"configuration":config,"environment":environment,"corpus_sha256":manifest["corpus_sha256"],"token_audit":token_audit}
    if resume is None:
        before={k:responses(torch,model,tokenizer,rows[k],config) for k in ("validation","transfer")}
        write_json(root/"baseline.json",before)
        write_json(root/"run.json",{**identity,"before_sha256":digest(before)})
    else:
        before=read_json(root/"baseline.json")
        if read_json(root/"run.json")!={**identity,"before_sha256":digest(before)}:
            raise ValueError("Run identity mismatch")
        if any((root/f"epoch-{i:02d}").exists() for i in range(resume+1,config["epochs"]+1)):
            raise ValueError("Resume from latest checkpoint only")
    if config["mode"]=="qlora":model=prepare_model_for_kbit_training(model,use_gradient_checkpointing=False)
    torch.manual_seed(config["seed"])
    corpus=manifest["corpus_sha256"]
    per_epoch=math.ceil(len(encoded)/config["batch"])
    if resume is None:
        model=get_peft_model(model,LoraConfig(r=config["rank"],lora_alpha=config["alpha"],lora_dropout=0.0,target_modules=["q_proj","v_proj"],bias="none",task_type="CAUSAL_LM"))
        first=1;losses=[]
    else:
        checkpoint=root/f"epoch-{resume:02d}"
        saved=verify_checkpoint(checkpoint,config,corpus,environment)
        losses=saved["losses"]
        if len(losses)!=resume*per_epoch:raise ValueError("Loss history length mismatch")
        model=PeftModel.from_pretrained(model,checkpoint,is_trainable=True)
        first=resume+1
    params={n:p for n,p in model.named_parameters() if p.requires_grad}
    if not params or any("lora_" not in n for n in params):
        raise RuntimeError("Unexpected trainable parameter")
    # PEFT normally promotes trainable adapters to float32. Hash explicitly converted tensors.
    def adapter_digest():
        return tensor_digest({n:p.detach().float() for n,p in params.items()})
    initial_hash=adapter_digest()
    for epoch in range(first,config["epochs"]+1):
        losses+=train_epoch(torch,model,encoded,tokenizer,config,epoch)
        save_checkpoint(root,epoch,model,config,corpus,losses,environment)
    final_hash=adapter_digest()
    if first<=config["epochs"] and initial_hash==final_hash:raise RuntimeError("Adapter did not change")
    after={k:responses(torch,model,tokenizer,rows[k],config) for k in ("validation","transfer")}
    quality=paired(before,after)
    report={"version":VERSION,"run":{**identity,"before_sha256":digest(before)},"before":before,"after":after,
            "quality":quality,"losses":losses,"optimizer_steps":len(losses),"trainable_parameters":sum(p.numel() for p in params.values()),
            "adapter_final_sha256":final_hash,"gpu_total_bytes":total,"training_performed":True,"automatic_promotion":False}
    write_json(root/"report.json",report)
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("audit","train"))
    p.add_argument("--mode",choices=("lora","qlora"),default="lora")
    p.add_argument("--epochs",type=int,default=1);p.add_argument("--batch",type=int,default=1)
    p.add_argument("--output",type=Path);p.add_argument("--resume-epoch",type=int)
    p.add_argument("--allow-download",action="store_true");p.add_argument("--allow-training",action="store_true")
    a=p.parse_args();cfg=configuration(a.mode,a.epochs,a.batch)
    if a.action=="audit":
        report=audit_only(cfg,a.allow_download)
    else:
        if a.output is None or not a.allow_training:p.error("Training requires output and explicit authorization")
        r=run(cfg,a.output,allow_training=True,allow_download=a.allow_download,resume=a.resume_epoch)
        report={"quality":r["quality"],"optimizer_steps":r["optimizer_steps"]}
    print(json.dumps(report,indent=2,ensure_ascii=False))

if __name__=="__main__":main()
