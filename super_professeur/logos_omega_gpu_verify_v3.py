"""Recover V3 evidence and run two inference-only restore cycles.

No optimizer, no training, no new candidate or audit exam. Recompute the
archived paired result and check exact restored outputs twice.
"""
import argparse
import hashlib
import json
from pathlib import Path
import time
from .logos_omega_gpu_compare import compare
from .logos_omega_gpu_diagnostic import MODEL,REVISION,MAX_OUTPUT
from .logos_omega_pretrained_pilot import partitions,prompt,append_record
from .logos_omega_gpu_train import write_json
from .logos_omega_neural import parameter_digest

BASE_SHA="5198a3cba1a6b77f4bc25c1a8eb155ce20cf9c73323bfce5870ac4dce39ac06e"
DIAGNOSTIC_SHA="da1f4166cef13e5d3e8e73595846d931dfd1ebf8ef2bfc62113e7e8c6b6f4aea"
RAW_SHA="b7b877ef3c5b7d4daccb36c107b3f8fa6a12dc8bed2e9b2f467fc0052601c500"

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def records(p):return [json.loads(x) for x in Path(p).read_text().splitlines() if x.strip()]

def verify_files(root,first):
    root=Path(root);first=Path(first);o=root/"output"
    if (root/"exit_code").read_text().strip()!="0":raise ValueError("V3 did not finish")
    source=first/"recovery"
    if sha(source/"diagnostic-report.json")!=DIAGNOSTIC_SHA or sha(source/"predictions.jsonl")!=RAW_SHA:
        raise ValueError("Original diagnostic evidence mismatch")
    pre=json.loads((root/"anchored-preflight.json").read_text())
    t=json.loads((o/"training.json").read_text())
    r=json.loads((o/"report.json").read_text())
    if pre["recipe"]!="anchored-v3" or pre["examples"]!=144 or pre["reference_completion_tolerant_correct"]!=144:
        raise ValueError("V3 curriculum mismatch")
    if t["steps"]!=144 or t["base_before"]!=BASE_SHA or t["base_after"]!=BASE_SHA or t["adapter_before"]==t["adapter_after"]:
        raise ValueError("V3 training integrity mismatch")
    if r["recipe"]!="anchored-v3" or r["curriculum_sha256"]!=pre["curriculum_sha256"] or not r["adapter_identity_verified"] or not r["training_performed"] or r["adapter_sha256"]!=t["adapter_after"] or t["checkpoint"]!=r["checkpoint"] or r["checkpoint"]!="adapter-step-144":
        raise ValueError("V3 report identity mismatch")
    prior=records(source/"predictions.jsonl")
    baseline=json.loads((source/"diagnostic-report.json").read_text())
    archived=records(o/"predictions.jsonl")
    rescored=compare(prior,baseline,archived)
    for k in ("partition_sha256","metrics","checks","eligible_for_manual_review"):
        if r[k]!=rescored[k]:raise ValueError("Archived comparison mismatch: "+k)
    manifests={}
    for step in [1]+list(range(12,145,12)):
        p=o/f"adapter-step-{step:03d}";m=json.loads((p/"manifest.json").read_text())
        if not {"adapter_model.safetensors","adapter_config.json"}<=set(m) or not set(m)<={"adapter_model.safetensors","adapter_config.json","README.md"}:
            raise ValueError("Invalid checkpoint manifest")
        for name,h in m.items():
            if (p/name).is_symlink() or sha(p/name)!=h:raise ValueError("Checkpoint file hash mismatch")
        manifests[p.name]=sha(p/"manifest.json")
    if json.loads((o/r["checkpoint"]/"manifest.json").read_text())!=t["adapter_files"]:
        raise ValueError("Final checkpoint differs from training report")
    return {"report_sha256":sha(o/"report.json"),"training_sha256":sha(o/"training.json"),
            "predictions_sha256":sha(o/"predictions.jsonl"),"preflight_sha256":sha(root/"anchored-preflight.json"),
            "adapter_parameter_sha256":t["adapter_after"],"base_parameter_sha256":BASE_SHA,
            "checkpoint_manifest_sha256":manifests,"rescored":rescored,"checkpoint":r["checkpoint"]}

def run(root,first,out,*,confirm=False):
    if not confirm:raise ValueError("Explicit recovery authorization required")
    start=time.monotonic();root=Path(root);out=Path(out)
    evidence=verify_files(root,first);out.mkdir(parents=True,exist_ok=False)
    write_json(out/"evidence.json",evidence)
    import torch
    from transformers import AutoModelForCausalLM,AutoTokenizer
    from peft import PeftModel
    from peft.utils import get_peft_model_state_dict
    if not torch.cuda.is_available() or torch.cuda.device_count()!=1 or not torch.cuda.is_bf16_supported():
        raise RuntimeError("Dedicated BF16 GPU required")
    opts={"revision":REVISION,"local_files_only":True,"trust_remote_code":False,"token":False}
    tokenizer=AutoTokenizer.from_pretrained(MODEL,**opts)
    base=AutoModelForCausalLM.from_pretrained(MODEL,torch_dtype=torch.bfloat16,device_map={"":"cuda:0"},use_safetensors=True,**opts).eval()
    saved=records(root/"output/predictions.jsonl")
    def signature(rows):
        return [(r["partition"],r["id"],r["raw"],r["generated_tokens"],r["hit_token_cap"]) for r in rows]
    cycles=[]
    for cycle in (1,2):
        model=PeftModel.from_pretrained(base,root/"output"/evidence["checkpoint"],is_trainable=False,local_files_only=True).eval()
        frozen={n:p for n,p in model.named_parameters() if "lora_" not in n}
        if parameter_digest(frozen)!=BASE_SHA or parameter_digest(get_peft_model_state_dict(model))!=evidence["adapter_parameter_sha256"] or any(p.requires_grad for p in model.parameters()):
            raise RuntimeError("Restored weight identity mismatch")
        model.config.use_cache=True;rows=[]
        with torch.inference_mode():
            for part,items in partitions().items():
                for q in items:
                    msg=tokenizer.apply_chat_template([{"role":"user","content":prompt(q)}],tokenize=False,add_generation_prompt=True)
                    encoded=tokenizer(msg,return_tensors="pt",add_special_tokens=False).to("cuda:0")
                    n=encoded["input_ids"].shape[-1]
                    if n>1024:raise ValueError("Input limit")
                    tokens=model.generate(**encoded,max_new_tokens=MAX_OUTPUT,do_sample=False,pad_token_id=tokenizer.eos_token_id)[0,n:]
                    r={"partition":part,"id":q["id"],"raw":tokenizer.decode(tokens,skip_special_tokens=True).strip(),"generated_tokens":int(tokens.numel()),"hit_token_cap":int(tokens.numel())>=MAX_OUTPUT}
                    append_record(out/f"cycle-{cycle}.jsonl",r);rows.append(r)
        cycles.append({"cycle":cycle,"cases":len(rows),"exact_output_match":signature(rows)==signature(saved),"matches":sum(a==b for a,b in zip(signature(rows),signature(saved))),"sha256":sha(out/f"cycle-{cycle}.jsonl")})
        if parameter_digest(frozen)!=BASE_SHA or parameter_digest(get_peft_model_state_dict(model))!=evidence["adapter_parameter_sha256"]:
            raise RuntimeError("Weights changed in recovery")
        del frozen
        base=model.unload()
        del model
    result={"evidence":evidence,"cycles":cycles,"restoration_passed":all(c["exact_output_match"] for c in cycles),
            "training_performed":False,"independent_exam_performed":False,"automatic_promotion":False,"seconds":time.monotonic()-start}
    write_json(out/"report.json",result)
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--v3",type=Path,required=True);p.add_argument("--first",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True);p.add_argument("--confirm-recovery",action="store_true")
    a=p.parse_args();print(json.dumps(run(a.v3,a.first,a.output,confirm=a.confirm_recovery),indent=2))
