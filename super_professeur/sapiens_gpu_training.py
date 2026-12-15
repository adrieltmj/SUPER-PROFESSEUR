"""Opt-in single-CUDA experimental LoRA/QLoRA runner; no automatic deployment."""
import argparse
import hashlib
import json
import math
import os
import random
from pathlib import Path
import tempfile
from .sapiens_curriculum import generate,validate,digest
from .sapiens_training import encode,MODEL,REVISION
from .sapiens_continual import replay,retention

MODELS={"smol135":(MODEL,REVISION),"qwen-math-1.5b":("Qwen/Qwen2.5-Math-1.5B-Instruct","f903dd76e2a9741d582f2a31248f1f5d0ac0e2bf")}

def configuration(profile,mode,epochs,batch,seed=20261215):
    if profile not in MODELS or mode not in ("lora","qlora") or type(epochs) is not int or not 1<=epochs<=3 or type(batch) is not int or batch not in (1,2,4):
        raise ValueError("Invalid training configuration")
    model,revision=MODELS[profile]
    return {"model":model,"revision":revision,"mode":mode,"epochs":epochs,"batch":batch,"seed":seed,"rank":8,"alpha":16,"learning_rate":0.01,"optimizer":"sgd_no_momentum","max_length":512}

def file_hash(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()

def write_json(path,data):
    with Path(path).open("x",encoding="utf-8") as f:
        json.dump(data,f,indent=2,ensure_ascii=False,allow_nan=False)

def save_checkpoint(root,epoch,model,config,corpus,losses,environment):
    root=Path(root)
    dest=root/f"epoch-{epoch:02d}"
    if dest.exists():
        raise FileExistsError(dest)
    with tempfile.TemporaryDirectory(prefix=".checkpoint-",dir=root) as temp:
        stage=Path(temp)/"checkpoint"
        stage.mkdir()
        model.save_pretrained(stage,safe_serialization=True)
        hashes={name:file_hash(stage/name) for name in ("adapter_config.json","adapter_model.safetensors")}
        manifest={"epoch":epoch,"configuration":config,"replay_sha256":corpus,"environment":environment,"losses":losses,"files":hashes,"automatic_promotion":False}
        write_json(stage/"manifest.json",manifest)
        stage.rename(dest)
    return dest

def verify_checkpoint(path,config,corpus,environment):
    path=Path(path)
    manifest=json.loads((path/"manifest.json").read_text(encoding="utf-8"))
    if manifest["configuration"]!=config or manifest["replay_sha256"]!=corpus or manifest["environment"]!=environment:
        raise ValueError("Checkpoint configuration, data or environment mismatch")
    epoch=manifest["epoch"]
    if type(epoch) is not int or not 1<=epoch<=config["epochs"] or path.name!=f"epoch-{epoch:02d}":
        raise ValueError("Invalid checkpoint epoch")
    if set(manifest["files"])!={"adapter_config.json","adapter_model.safetensors"}:
        raise ValueError("Invalid checkpoint files")
    for name,sha in manifest["files"].items():
        if file_hash(path/name)!=sha:
            raise ValueError("Checkpoint checksum mismatch")
    if (path/"adapter_model.bin").exists():
        raise ValueError("Unexpected pickle weights")
    if not isinstance(manifest["losses"],list) or any(type(x) not in (float,int) or not math.isfinite(x) for x in manifest["losses"]):
        raise ValueError("Invalid loss history")
    return manifest

def responses(torch,model,tokenizer,rows):
    model.eval()
    result=[]
    with torch.inference_mode():
        for row in rows:
            ids=tokenizer.apply_chat_template([{"role":"user","content":row["prompt"]}],tokenize=True,add_generation_prompt=True)
            if len(ids)>512:
                raise ValueError("Prompt exceeds budget")
            x=torch.tensor([ids],device="cuda:0")
            generated=model.generate(input_ids=x,attention_mask=torch.ones_like(x),max_new_tokens=32,do_sample=False,pad_token_id=tokenizer.pad_token_id)
            result.append({"id":row["id"],"output":tokenizer.decode(generated[0,len(ids):],skip_special_tokens=True)})
    return result

def train_epoch(torch,model,encoded,tokenizer,config,epoch):
    torch.manual_seed(config["seed"]+epoch)
    torch.cuda.manual_seed_all(config["seed"]+epoch)
    order=list(range(len(encoded)))
    random.Random(config["seed"]+epoch).shuffle(order)
    params=[p for p in model.parameters() if p.requires_grad]
    if not params:
        raise RuntimeError("No trainable parameters")
    # Stateless optimizer: restart at epoch boundaries without loading pickle.
    optimizer=torch.optim.SGD(params,lr=config["learning_rate"],momentum=0)
    model.train()
    losses=[]
    batch=config["batch"]
    for start in range(0,len(order),batch):
        group=[encoded[i] for i in order[start:start+batch]]
        length=max(len(x) for x,y in group)
        x=torch.tensor([a+[tokenizer.pad_token_id]*(length-len(a)) for a,b in group],device="cuda:0")
        y=torch.tensor([b+[-100]*(length-len(b)) for a,b in group],device="cuda:0")
        mask=torch.tensor([[1]*len(a)+[0]*(length-len(a)) for a,b in group],device="cuda:0")
        optimizer.zero_grad(set_to_none=True)
        loss=model(input_ids=x,labels=y,attention_mask=mask,use_cache=False).loss
        if not torch.isfinite(loss):
            raise RuntimeError("Nonfinite training loss")
        loss.backward()
        torch.nn.utils.clip_grad_norm_(params,1.0,error_if_nonfinite=True)
        optimizer.step()
        losses.append(float(loss.detach().cpu()))
    return losses

def run(config,root,*,allow_download=False,resume=None):
    # No default dependency import or CUDA access in the ordinary API/CI.
    os.environ["HF_HUB_DISABLE_TELEMETRY"]="1"
    os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"]="1"
    import torch
    import transformers
    import peft
    from transformers import AutoTokenizer,AutoModelForCausalLM,BitsAndBytesConfig
    from peft import LoraConfig,get_peft_model,PeftModel,prepare_model_for_kbit_training
    if not torch.cuda.is_available() or torch.cuda.device_count()!=1:
        raise RuntimeError("Exactly one visible NVIDIA CUDA device required")
    free,total=torch.cuda.mem_get_info(0)
    if free<6*1024**3:
        raise RuntimeError("At least 6 GiB free VRAM required; not a guarantee against OOM")
    precision=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    environment={"torch":torch.__version__,"transformers":transformers.__version__,"peft":peft.__version__,"cuda":torch.version.cuda,"gpu":torch.cuda.get_device_name(0),"dtype":str(precision)}
    kwargs={"revision":config["revision"],"trust_remote_code":False,"local_files_only":not allow_download,"token":False}
    tokenizer=AutoTokenizer.from_pretrained(config["model"],**kwargs)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token_id=tokenizer.eos_token_id
    if tokenizer.pad_token_id is None:
        raise ValueError("Missing padding token")
    load={**kwargs,"use_safetensors":True,"torch_dtype":precision,"device_map":{"":0}}
    if config["mode"]=="qlora":
        import bitsandbytes
        environment["bitsandbytes"]=bitsandbytes.__version__
        load["quantization_config"]=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=precision)
    model=AutoModelForCausalLM.from_pretrained(config["model"],**load)
    splits=generate()
    source=validate(splits)
    root=Path(root)
    root.mkdir(parents=True,exist_ok=True)
    # Recompute all raw outputs with the frozen base on every run, including resume.
    diagnostic=responses(torch,model,tokenizer,splits["train"])
    before={k:responses(torch,model,tokenizer,splits[k]) for k in ("validation","transfer")}
    rows,replay_manifest=replay(diagnostic)
    corpus=digest(rows)
    run_identity={"configuration":config,"environment":environment,"source_corpus_sha256":source["corpus_sha256"],"replay_sha256":corpus,"before_sha256":digest(before)}
    if resume is None:
        write_json(root/"run.json",run_identity)
    elif json.loads((root/"run.json").read_text(encoding="utf-8"))!=run_identity:
        raise ValueError("Run identity mismatch")
    canonical_rows={r["id"]:r for r in splits["train"]}
    encoded=[encode(tokenizer,canonical_rows[r["id"]]) for r in rows]
    if config["mode"]=="qlora":
        model=prepare_model_for_kbit_training(model,use_gradient_checkpointing=False)
    torch.manual_seed(config["seed"])
    if resume is None:
        model=get_peft_model(model,LoraConfig(r=config["rank"],lora_alpha=config["alpha"],lora_dropout=0.0,target_modules=["q_proj","v_proj"],bias="none",task_type="CAUSAL_LM"))
        first=1
        losses=[]
    else:
        path=root/f"epoch-{resume:02d}"
        m=verify_checkpoint(path,config,corpus,environment)
        model=PeftModel.from_pretrained(model,path,is_trainable=True)
        first=m["epoch"]+1
        losses=m["losses"]
    if any("lora_" not in name for name,p in model.named_parameters() if p.requires_grad):
        raise RuntimeError("Unexpected trainable base parameter")
    trainable=sum(p.numel() for p in model.parameters() if p.requires_grad)
    for epoch in range(first,config["epochs"]+1):
        losses+=train_epoch(torch,model,encoded,tokenizer,config,epoch)
        save_checkpoint(root,epoch,model,config,corpus,losses,environment)
    after={k:responses(torch,model,tokenizer,splits[k]) for k in ("validation","transfer")}
    quality=retention(before,after)
    report={"run":run_identity,"replay":replay_manifest,"before":before,"after":after,"quality":quality,"losses":losses,"trainable_parameters":trainable,"training_steps_recorded":len(losses),"gpu_total_bytes":total,"automatic_promotion":False}
    write_json(root/"report.json",report)
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--profile",choices=MODELS,default="smol135")
    p.add_argument("--mode",choices=("lora","qlora"),default="lora")
    p.add_argument("--epochs",type=int,default=1)
    p.add_argument("--batch",type=int,default=1)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--resume-epoch",type=int,choices=(1,2,3))
    p.add_argument("--allow-download",action="store_true")
    p.add_argument("--allow-training",action="store_true")
    a=p.parse_args()
    if not a.allow_training:
        p.error("Explicit training authorization required")
    cfg=configuration(a.profile,a.mode,a.epochs,a.batch)
    report=run(cfg,a.output,allow_download=a.allow_download,resume=a.resume_epoch)
    print(json.dumps({"quality":report["quality"],"training_steps_recorded":report["training_steps_recorded"]},indent=2))
    return 0 if report["quality"]["internal_gate_passed"] else 1

if __name__=="__main__":
    raise SystemExit(main())
