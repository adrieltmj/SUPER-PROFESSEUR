"""Small staged LoRA experiment on CPU or explicitly authorized local CUDA.

Not full expert training. No provisioning, network API, or automatic promotion.
"""
import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
import random
import shutil
import time
from .science import digest
from .sapiens_supremacy import combined
from .sapiens_unified import build,grade_one
from .sapiens_expanded import grade as grade_expanded
from .sapiens_pedagogical_alignment import pairs
from .sapiens_multitask_gpu import configuration,audit,encode,load_tokenizer
from .sapiens_gpu_training import save_checkpoint,verify_checkpoint,write_json
from .sapiens_training import tensor_digest

VERSION="supremacy-staged-pilot-v1"

def select(rows,source,count):
    # Round-robin by family/language, deterministic shuffled order within each group.
    groups=defaultdict(list)
    for row in rows:
        if row["source"]==source:groups[(row["family"],row["language"])].append(row)
    rng=random.Random(20261215)
    for items in groups.values():rng.shuffle(items)
    result=[]
    while len(result)<count:
        for key in sorted(groups):
            if groups[key]:result.append(groups[key].pop())
            if len(result)==count:break
        else:
            if not any(groups.values()) and len(result)<count:raise ValueError("Insufficient samples")
    return result

def curriculum():
    rows,manifest=combined()
    preferences,pref_manifest=pairs()
    stages=[
        ("fundamentals",select(rows["train"],"indexed",16)+select(rows["train"],"universal",16)),
        ("science",select(rows["train"],"advanced",16)+select(rows["train"],"expanded",16)),
        ("reasoning",select(rows["train"],"deep",32)),
        ("pedagogy",[{ "id":"hint:"+p["id"],"source":"hint","prompt":p["prompt"],"completion":p["chosen"]} for p in preferences]),
    ]
    heldout={split:[r for source in ("indexed","universal","advanced","deep","expanded") for r in select(rows[split],source,2)] for split in ("validation","transfer")}
    train_ids=[r["id"] for _,items in stages for r in items]
    evaluation_ids=[r["id"] for items in heldout.values() for r in items]
    if len(set(train_ids+evaluation_ids))!=len(train_ids+evaluation_ids):raise RuntimeError("Split identity collision")
    if any(p["source_training_id"] not in {r["id"] for r in rows["train"]} for p in preferences):raise RuntimeError("Invalid preference provenance")
    result={"version":VERSION,"corpus_sha256":manifest["corpus_sha256"],"corpus_counts":manifest["counts"],
            "stage_counts":{name:len(items) for name,items in stages},"evaluation_counts":{s:len(v) for s,v in heldout.items()},
            "training_ids":train_ids,"evaluation_ids":evaluation_ids,"preference_sha256":pref_manifest["sha256"],
            "pedagogy_objective":"supervised_hint_imitation_not_preference_optimization",
            "independent_benchmark":False}
    return rows,stages,heldout,result|{"plan_sha256":digest(result)}

def assess(heldout,before,after):
    _,keys,_=build()
    result={}
    for split,items in heldout.items():
        ids={r["id"] for r in items}
        if set(before[split])!=ids or set(after[split])!=ids:raise ValueError("Evaluation IDs differ")
        groups=defaultdict(lambda:{"total":0,"before":0,"after":0,"gained":0,"lost":0})
        records=[]
        for r in items:
            def correct(value):
                if not isinstance(value,str) or len(value)>8192: return False
                if r["source"]=="absolute_methods":
                    from .sapiens_absolute_corpus import grade
                    return grade(r,value)
                return grade_expanded(r,value) if r["source"]=="expanded" else grade_one(r,keys[r["id"]],value)
            b,a=correct(before[split][r["id"]]),correct(after[split][r["id"]])
            g=groups[r["source"]];g["total"]+=1;g["before"]+=int(b);g["after"]+=int(a)
            g["gained"]+=int(a and not b);g["lost"]+=int(b and not a)
            records.append({"id":r["id"],"before":b,"after":a})
        result[split]={"by_source":dict(groups),"total":len(items),"before":sum(x["before"] for x in records),
                       "after":sum(x["after"] for x in records),"lost":sum(x["before"] and not x["after"] for x in records),"records":records}
    return {"splits":result,"sample_only":True,"pedagogical_quality_measured":False,
            "independent_execution_verified":False,"expert_quality_certified":False,"promotion_allowed":False}

def experiment_config(preset,device):
    if preset not in ("baseline","adamw_repeat","grand","absolute") or device not in ("cpu","cuda"):raise ValueError("Invalid staged experiment")
    cfg=configuration("lora",1,4)|{"version":VERSION,"epochs":4,"precision":"float32" if device=="cpu" else "bf16","device":device,"generation_tokens":96,
        "preset":preset,"stage_repeats":1 if preset=="baseline" else 3}
    if preset in ("adamw_repeat","grand","absolute"):cfg.update(optimizer="adamw_stage_reset",learning_rate=0.0003,weight_decay=0.01)
    if preset=="grand":
        if device!="cuda":raise ValueError("Grand corpus requires explicitly authorized CUDA")
        cfg.update(epochs=2,stage_repeats=1,generation_tokens=256,version="grand-synthetic-v1")
    if preset=="absolute":
        if device!="cuda":raise ValueError("Absolute corpus requires authorized CUDA")
        cfg.update(epochs=1,stage_repeats=2,generation_tokens=256,version="absolute-sft-v1")
    return cfg

def run(root,device="cpu",*,allow_compute=False,allow_download=False,preset="baseline",max_minutes=None,reviews=None,budget_inputs=None):
    if allow_compute is not True:raise ValueError("Explicit compute authorization required")
    cfg=experiment_config(preset,device)
    if preset in ("grand","absolute") and (type(max_minutes) is not int or not 1<=max_minutes<=1440):raise ValueError("Grand runtime cap required")
    admission_evidence=None
    if preset=="absolute":
        from .sapiens_absolute_admission import corpus as absolute_corpus
        from .sapiens_absolute_sft import require_reviews,budget
        from .math_tools import rational
        _,manifest=absolute_corpus()
        checked=require_reviews(manifest,reviews)
        if not isinstance(budget_inputs,(tuple,list)) or len(budget_inputs)!=5:raise ValueError("Explicit budget inputs required")
        projection=budget(*budget_inputs)
        if not projection["within_declared_cap"] or rational(budget_inputs[0])*max_minutes/60>rational(budget_inputs[1]):raise ValueError("Compute budget exceeded")
        admission_evidence={"reviews":checked,"projection":projection,"corpus_sha256":manifest["corpus_sha256"],"review_authenticity_independently_verified":False}
    deadline=None if max_minutes is None else time.monotonic()+60*max_minutes
    def check_deadline():
        if deadline is not None and time.monotonic()>=deadline:raise TimeoutError("Operator runtime budget reached; no new operation admitted")
    import torch
    import transformers
    import peft
    from transformers import AutoModelForCausalLM
    from peft import LoraConfig,get_peft_model,PeftModel
    root=Path(root)
    if not root.parent.is_dir() or shutil.disk_usage(root.parent).free<3*1024**3:raise ValueError("At least 3 GiB free disk required")
    if device=="cuda" and (not torch.cuda.is_available() or torch.cuda.device_count()!=1 or not torch.cuda.is_bf16_supported() or torch.cuda.mem_get_info(0)[0]<6*1024**3):
        raise RuntimeError("Single BF16 CUDA device with 6 GiB free required")
    torch.set_num_threads(2);torch.manual_seed(20261215)
    if device=="cuda":torch.cuda.manual_seed_all(20261215)
    if preset=="grand":
        from .sapiens_grand_training import curriculum as grand_curriculum
        rows,stages,heldout,plan=grand_curriculum()
    elif preset=="absolute":
        from .sapiens_absolute_sft import curriculum as absolute_curriculum
        rows,stages,heldout,plan=absolute_curriculum()
    else:rows,stages,heldout,plan=curriculum()
    check_deadline()
    tokenizer,options=load_tokenizer(cfg,allow_download)
    _,token_report=audit(tokenizer,rows,cfg)
    encoded=[(name,[encode(tokenizer,r,cfg) for r in items]) for name,items in stages]
    check_deadline()
    root.mkdir(exist_ok=False)
    dtype=torch.float32 if device=="cpu" else torch.bfloat16
    model=AutoModelForCausalLM.from_pretrained(cfg["model"],**options,use_safetensors=True,torch_dtype=dtype).to(device)
    if cfg["max_length"]>getattr(model.config,"max_position_embeddings",0):raise ValueError("Model context too short")
    sources=("indexed","universal","advanced","deep","expanded")+(("absolute_methods",) if preset=="absolute" else ())
    probe_items=[next(r for _,items in stages for r in items if r["source"]==source) for source in sources]
    probe={"seen_training":probe_items}
    def responses(m,splits=heldout):
        m.eval();out={}
        with torch.inference_mode():
            for split,items in splits.items():
                out[split]={}
                for r in items:
                    check_deadline()
                    ids=tokenizer.apply_chat_template([{"role":"user","content":r["prompt"]}],tokenize=True,add_generation_prompt=True)
                    x=torch.tensor([ids],device=device)
                    y=m.generate(input_ids=x,attention_mask=torch.ones_like(x),max_new_tokens=cfg["generation_tokens"],do_sample=False,pad_token_id=tokenizer.pad_token_id)
                    out[split][r["id"]]=tokenizer.decode(y[0,len(ids):],skip_special_tokens=True)
        return out
    before=responses(model);write_json(root/"baseline.json",before)
    fit_before=responses(model,probe)
    model=get_peft_model(model,LoraConfig(r=cfg["rank"],lora_alpha=cfg["alpha"],lora_dropout=0.,target_modules=["q_proj","v_proj"],bias="none",task_type="CAUSAL_LM"))
    params={n:p for n,p in model.named_parameters() if p.requires_grad}
    if not params or any("lora_" not in n for n in params):raise RuntimeError("Unexpected trainable parameters")
    def adapter_hash(m):return tensor_digest({n:p.detach().float() for n,p in m.named_parameters() if p.requires_grad})
    initial=adapter_hash(model);frozen={n:p for n,p in model.named_parameters() if not p.requires_grad}
    frozen_hash=tensor_digest({n:p.detach().float() for n,p in frozen.items()})
    environment={"torch":str(torch.__version__),"transformers":transformers.__version__,"peft":peft.__version__,"device":device}
    if device=="cuda":environment["gpu"]=torch.cuda.get_device_name(0)
    identity=digest({"plan":plan,"token_audit":token_report,"encoding":encoded})
    write_json(root/"plan.json",plan)
    losses=[];stage_reports=[]
    for epoch,(name,items) in enumerate(encoded,1):
        order=[]
        for repeat in range(cfg["stage_repeats"]):
            part=list(range(len(items)));random.Random(cfg["seed"]+epoch+100*repeat).shuffle(part);order.extend(part)
        optimizer=(torch.optim.SGD(list(params.values()),lr=cfg["learning_rate"],momentum=0) if preset=="baseline"
                   else torch.optim.AdamW(list(params.values()),lr=cfg["learning_rate"],weight_decay=cfg["weight_decay"]))
        model.train();start=time.monotonic();previous=adapter_hash(model);stage_losses=[]
        for i in range(0,len(order),cfg["batch"]):
            check_deadline()
            group=[items[j] for j in order[i:i+cfg["batch"]]]
            length=max(len(x) for x,y in group);pad=tokenizer.pad_token_id
            x=torch.tensor([a+[pad]*(length-len(a)) for a,b in group],device=device)
            y=torch.tensor([b+[-100]*(length-len(b)) for a,b in group],device=device)
            mask=torch.tensor([[1]*len(a)+[0]*(length-len(a)) for a,b in group],device=device)
            optimizer.zero_grad(set_to_none=True);loss=model(input_ids=x,labels=y,attention_mask=mask,use_cache=False).loss
            if not torch.isfinite(loss):raise RuntimeError("Nonfinite loss")
            loss.backward();torch.nn.utils.clip_grad_norm_(list(params.values()),1.,error_if_nonfinite=True);optimizer.step()
            stage_losses.append(float(loss.detach().cpu()))
        losses+=stage_losses
        current=adapter_hash(model)
        if current==previous:raise RuntimeError("Adapter did not change")
        check_deadline()
        checkpoint=save_checkpoint(root,epoch,model,cfg,identity,losses,environment)
        verify_checkpoint(checkpoint,cfg,identity,environment)
        stage_reports.append({"stage":name,"examples":len(items),"steps":len(stage_losses),"mean_loss":sum(stage_losses)/len(stage_losses),"seconds":time.monotonic()-start,"adapter_sha256":current})
    final=adapter_hash(model)
    if final==initial or frozen_hash!=tensor_digest({n:p.detach().float() for n,p in frozen.items()}):raise RuntimeError("Parameter integrity failed")
    after=responses(model)
    write_json(root/"outputs.json",{"before":before,"after":after})
    if preset=="grand":
        from .sapiens_replay_guard import retention
        quality=retention(before,after)
    elif preset=="absolute":
        from .sapiens_absolute_sft import paired
        quality=paired(heldout,before,after)
    else:quality=assess(heldout,before,after)
    from .sapiens_absolute_diagnostics import report as diagnostic_report
    diagnostics=diagnostic_report(heldout,before,after,absolute=preset=="absolute")
    write_json(root/"diagnostics.json",diagnostics)
    fit_after=responses(model,probe)
    fit_quality=assess(probe,fit_before,fit_after)
    write_json(root/"training_fit.json",{"before":fit_before,"after":fit_after,"quality":fit_quality,"ids":[r["id"] for r in probe_items]})
    count=sum(p.numel() for p in params.values())
    del loss,optimizer,params,frozen,model
    check_deadline()
    if device=="cuda":torch.cuda.empty_cache()
    restored_base=AutoModelForCausalLM.from_pretrained(cfg["model"],**options,use_safetensors=True,torch_dtype=dtype).to(device)
    restored=PeftModel.from_pretrained(restored_base,checkpoint,is_trainable=True)
    if adapter_hash(restored)!=final:raise RuntimeError("Checkpoint reload differs")
    check_deadline()
    data={"version":cfg["version"],"configuration":cfg,"environment":environment,"plan":plan,"token_audit":token_report,
          "stages":stage_reports,"optimizer_steps":len(losses),"actual_stage_passes":cfg["stage_repeats"],"epoch_label_means_stage_index":True,"losses":losses,"trainable_parameters":count,
          "adapter_before_sha256":initial,"adapter_after_sha256":final,"base_unchanged":True,"checkpoint_reload_verified":True,
          "outputs_sha256":digest({"before":before,"after":after}),"quality":quality,"diagnostics_sha256":diagnostics["report_sha256"],
          "training_fit_probe":fit_quality,"training_fit_is_not_generalization":True,"training_performed":True,
          "full_corpus_training_performed":preset in ("grand","absolute"),"admission_evidence":admission_evidence,"runtime_cap_minutes":max_minutes,"provider_shutdown_guaranteed":False,"expert_quality_certified":False,"automatic_promotion":False}
    result=data|{"report_sha256":digest(data)}
    write_json(root/"report.json",result)
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--device",choices=("cpu","cuda"),default="cpu")
    p.add_argument("--preset",choices=("baseline","adamw_repeat"),default="baseline")
    p.add_argument("--allow-compute",action="store_true");p.add_argument("--allow-download",action="store_true")
    a=p.parse_args()
    print(json.dumps(run(a.output,a.device,allow_compute=a.allow_compute,allow_download=a.allow_download,preset=a.preset),indent=2,ensure_ascii=False,allow_nan=False))
if __name__=="__main__":main()
