"""Experimental 7B LoRA pilot; local cache only, no paid provisioning.

Admission must be explicit and bound to reviewed evidence. No automatic
promotion; development pairs are not an independent exam.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import time
from .logos_omega_gpu_review import read,prepare
from .logos_omega_gpu_preflight import preflight
from .logos_omega_gpu_diagnostic import MODEL,REVISION,MAX_OUTPUT
from .logos_omega_pretrained_pilot import partitions,prompt,append_record
from .logos_omega_gpu_compare import compare
from .logos_omega_neural import parameter_digest
from .sapiens_training import encode
from .logos_omega_gpu_balanced import select_recipe,recipe_config,RECIPE,RECIPE_V3
from .logos_omega_gpu_anchored import supervised_kl

def authorize(review,report_sha,approved_sha,confirm,admit_failed_gate):
    if confirm is not True or approved_sha!=report_sha:
        raise ValueError("Explicit authorization tied to reviewed report required")
    if review["requires_owner_review"] and admit_failed_gate is not True:
        raise ValueError("Original gate failed; separate owner admission required")

def write_json(path,data):
    path=Path(path);tmp=path.with_suffix(path.suffix+".tmp")
    with tmp.open("x",encoding="utf-8") as f:
        json.dump(data,f,ensure_ascii=False,indent=2)
        f.flush();os.fsync(f.fileno())
    os.replace(tmp,path)

def save_adapter(model,root,step):
    path=root/f"adapter-step-{step:03d}"
    tmp=root/f".adapter-step-{step:03d}.tmp"
    if path.exists() or tmp.exists():raise FileExistsError(path)
    tmp.mkdir()
    model.save_pretrained(tmp,safe_serialization=True)
    files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in tmp.iterdir() if p.is_file()}
    if "adapter_model.safetensors" not in files or "adapter_config.json" not in files:
        raise RuntimeError("Incomplete adapter")
    write_json(tmp/"manifest.json",files)
    for p in tmp.iterdir():
        if p.is_file():
            with p.open("rb") as f:os.fsync(f.fileno())
    os.rename(tmp,path)
    fd=os.open(root,os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)
    return path,files

def train_steps(model,tokenizer,rows,root,progress,*,device,learning_rate=.0001,kl_weight=0.0):
    """Shared exact training loop for real GPU pilot and tiny CPU regression test."""
    import torch
    if learning_rate not in (1e-4,2e-5):raise ValueError("Unapproved learning rate")
    if kl_weight not in (0.0,1.0):raise ValueError("Unapproved KL weight")
    params={n:p for n,p in model.named_parameters() if p.requires_grad}
    if not params or any("lora_" not in n for n in params):
        raise RuntimeError("Unexpected trainable weights")
    model.gradient_checkpointing_enable()
    model.enable_input_require_grads()
    model.config.use_cache=False
    optimizer=torch.optim.AdamW(list(params.values()),lr=learning_rate)
    model.train()
    losses=[]
    for step,row in enumerate(rows,1):
        ids,labels=encode(tokenizer,row)
        inputs=torch.tensor([ids],device=device)
        targets=torch.tensor([labels],device=device)
        optimizer.zero_grad(set_to_none=True)
        kwargs={"input_ids":inputs,"attention_mask":torch.ones_like(inputs),"use_cache":False}
        teacher_logits=None
        if kl_weight:
            model.eval()
            with model.disable_adapter(),torch.no_grad():
                teacher_logits=model(**kwargs).logits.detach()
            model.train()
        student=model(**kwargs,labels=targets)
        ce=student.loss
        kl=supervised_kl(student.logits,teacher_logits,targets) if kl_weight else ce.new_zeros(())
        loss=ce+kl_weight*kl
        if not torch.isfinite(loss):raise RuntimeError("Nonfinite loss")
        loss.backward()
        torch.nn.utils.clip_grad_norm_(list(params.values()),1.0,error_if_nonfinite=True)
        optimizer.step()
        losses.append(float(loss.detach()))
        append_record(progress,{"stage":"training","step":step,"total":len(rows),"loss":losses[-1],"cross_entropy":float(ce.detach()),"teacher_kl":float(kl.detach()),
                                "gpu_peak_bytes":torch.cuda.max_memory_allocated() if device=="cuda:0" else None})
        if step==1 or step%12==0 or step==len(rows):
            path,files=save_adapter(model,root,step)
    model.eval()
    return losses,path,files

def run(predictions,report_path,root,*,approved_sha,confirm_training=False,admit_failed_gate=False,recipe="original-v1"):
    raw,rsha=read(predictions);rep,psha=read(report_path)
    records=[json.loads(l) for l in raw.splitlines() if l.strip()]
    report=json.loads(rep);proposal=prepare(records,report)
    authorize(proposal["review"],psha,approved_sha,confirm_training,admit_failed_gate)
    config=recipe_config(recipe)
    selection=select_recipe(recipe,proposal["selection"])
    root=Path(root);root.mkdir(parents=True,exist_ok=False)
    progress=root/"progress.jsonl"
    start=time.monotonic()
    import torch
    from transformers import AutoTokenizer,AutoModelForCausalLM
    from peft import LoraConfig,TaskType,get_peft_model,PeftModel
    from peft.utils import get_peft_model_state_dict
    if not torch.cuda.is_available() or torch.cuda.device_count()!=1 or not torch.cuda.is_bf16_supported():
        raise RuntimeError("Dedicated BF16 GPU required")
    free,total=torch.cuda.mem_get_info()
    if total<40*1024**3 or free<38*1024**3:
        raise RuntimeError("Insufficient free GPU memory")
    opts={"revision":REVISION,"local_files_only":True,"trust_remote_code":False,"token":False}
    tokenizer=AutoTokenizer.from_pretrained(MODEL,**opts)
    plan=preflight(records,report,tokenizer,recipe=recipe)
    if plan["curriculum_sha256"]!=selection["curriculum_sha256"] or plan["reference_completion_tolerant_correct"]!=plan["examples"]:
        raise ValueError("Reference completion review failed")
    write_json(root/"plan.json",{"plan":plan,"source_sha256":{"predictions":rsha,"report":psha},
        "original_gate_passed":proposal["review"]["original_gate_passed"],"exception_admitted":admit_failed_gate})
    append_record(progress,{"stage":"loading_cached_model"})
    torch.manual_seed(20261213)
    model=AutoModelForCausalLM.from_pretrained(MODEL,torch_dtype=torch.bfloat16,
             device_map={"":"cuda:0"},use_safetensors=True,**opts)
    if model.config.model_type!="qwen2":raise ValueError("Unexpected model architecture")
    model=get_peft_model(model,LoraConfig(task_type=TaskType.CAUSAL_LM,r=8,lora_alpha=16,
                          lora_dropout=0.0,bias="none",target_modules=["q_proj","v_proj"]))
    params={n:p for n,p in model.named_parameters() if p.requires_grad}
    frozen={n:p for n,p in model.named_parameters() if not p.requires_grad}
    if not params or not frozen or any("lora_" not in n for n in params):
        raise RuntimeError("Unexpected trainable weights")
    base_before=parameter_digest(frozen)
    adapter_before=parameter_digest(get_peft_model_state_dict(model))
    losses,path,files=train_steps(model,tokenizer,selection["rows"],root,progress,device="cuda:0",learning_rate=config["learning_rate"],kl_weight=config.get("kl_weight",0.0))
    model.eval()
    base_after=parameter_digest(frozen)
    adapter_after=parameter_digest(get_peft_model_state_dict(model))
    if base_before!=base_after or adapter_before==adapter_after:
        raise RuntimeError("Weight integrity check failed")
    write_json(root/"training.json",{"steps":len(losses),"losses":losses,"base_before":base_before,
               "base_after":base_after,"adapter_before":adapter_before,"adapter_after":adapter_after,
               "trainable_parameters":sum(p.numel() for p in params.values()),"adapter_files":files,
               "checkpoint":path.name,"training_performed":True,"automatic_promotion":False})
    del params,frozen
    model.gradient_checkpointing_disable()
    model.disable_input_require_grads()
    base=model.unload()
    model=PeftModel.from_pretrained(base,path,is_trainable=False,local_files_only=True).eval()
    if parameter_digest(get_peft_model_state_dict(model))!=adapter_after:
        raise RuntimeError("Restored adapter mismatch")
    model.config.use_cache=True
    append_record(progress,{"stage":"saved_adapter_reloaded"})
    after=[]
    with torch.inference_mode():
        for part,items in partitions().items():
            for row in items:
                text=tokenizer.apply_chat_template([{"role":"user","content":prompt(row)}],
                      tokenize=False,add_generation_prompt=True)
                encoded=tokenizer(text,return_tensors="pt",add_special_tokens=False).to("cuda:0")
                n=encoded["input_ids"].shape[-1]
                if n>1024:raise RuntimeError("Input token limit")
                out=model.generate(**encoded,max_new_tokens=MAX_OUTPUT,do_sample=False,
                       pad_token_id=tokenizer.eos_token_id)[0,n:]
                rec={"partition":part,"id":row["id"],"raw":tokenizer.decode(out,skip_special_tokens=True).strip(),
                     "generated_tokens":int(out.numel()),"hit_token_cap":int(out.numel())>=MAX_OUTPUT}
                append_record(root/"predictions.jsonl",rec);after.append(rec)
    result=compare(records,report,after)
    result.update(recipe=recipe,curriculum_sha256=selection["curriculum_sha256"],adapter_identity_verified=True,training_performed=True,seconds=time.monotonic()-start,
                  checkpoint=path.name,adapter_sha256=adapter_after,automatic_promotion=False)
    write_json(root/"report.json",result)
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--predictions",type=Path,required=True)
    p.add_argument("--report",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--approved-report-sha256",required=True)
    p.add_argument("--confirm-training",action="store_true")
    p.add_argument("--admit-failed-gate",action="store_true")
    p.add_argument("--recipe",choices=("original-v1",RECIPE,RECIPE_V3),default="original-v1")
    a=p.parse_args()
    print(json.dumps(run(a.predictions,a.report,a.output,approved_sha=a.approved_report_sha256,
                         confirm_training=a.confirm_training,admit_failed_gate=a.admit_failed_gate,recipe=a.recipe),indent=2))

if __name__=="__main__":main()
