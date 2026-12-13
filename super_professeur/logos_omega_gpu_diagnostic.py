"""Bounded evaluation-only GPU pilot. No weights modified, no audit answers.

Run under the operator's native stop lease. The 384-token protocol is new;
it must not be compared as if identical to the earlier 64-token screens.
"""
import argparse
import json
import time
from pathlib import Path
from .logos_omega_pretrained_pilot import partitions,prompt,append_record
from .logos_omega_foundation import digest,parse,expected
from .logos_omega_rescore import tolerant
from .logos_omega_stronger_base import score

MODEL="Qwen/Qwen2.5-7B-Instruct"
REVISION="605f1116cfdfd9f5d5eb7d3f9ee2c546d1b1a0e3"
MAX_OUTPUT=384

def gate(metrics):
    if set(metrics)!={"diagnostic","reserved"} or any(m["total"]!=12 for m in metrics.values()):
        return False
    return all(m["strict_correct"]>=6 for m in metrics.values())

def run(root):
    root=Path(root);root.mkdir(parents=True,exist_ok=False)
    import torch
    from transformers import AutoModelForCausalLM,AutoTokenizer
    from huggingface_hub import HfApi
    start=time.monotonic()
    if not torch.cuda.is_available() or torch.cuda.device_count()!=1:
        raise RuntimeError("Dedicated CUDA device required")
    if torch.cuda.get_device_properties(0).total_memory<40*1024**3:
        raise RuntimeError("Insufficient VRAM")
    info=HfApi().model_info(MODEL,revision=REVISION,token=False)
    if info.sha!=REVISION or getattr(info.card_data,"license",None)!="apache-2.0":
        raise ValueError("Pinned model or license mismatch")
    append_record(root/"progress.jsonl",{"stage":"loading","model":MODEL,"revision":REVISION})
    opts={"revision":REVISION,"trust_remote_code":False,"token":False}
    tokenizer=AutoTokenizer.from_pretrained(MODEL,**opts)
    model=AutoModelForCausalLM.from_pretrained(MODEL,torch_dtype=torch.bfloat16,
             device_map={"":"cuda:0"},use_safetensors=True,**opts).eval()
    append_record(root/"progress.jsonl",{"stage":"loaded","seconds":time.monotonic()-start})
    groups=partitions()
    metrics={};stops={}
    with torch.inference_mode():
        for part,rows in groups.items():
            records=[]
            for row in rows:
                message=prompt(row)
                text=tokenizer.apply_chat_template([{"role":"user","content":message}],tokenize=False,add_generation_prompt=True)
                encoded=tokenizer(text,return_tensors="pt",add_special_tokens=False).to("cuda:0")
                n=encoded["input_ids"].shape[-1]
                if n>1024:raise RuntimeError("Input token limit")
                t=time.monotonic()
                out=model.generate(**encoded,max_new_tokens=MAX_OUTPUT,do_sample=False,pad_token_id=tokenizer.eos_token_id)[0,n:]
                raw=tokenizer.decode(out,skip_special_tokens=True).strip()
                record={"id":row["id"],"raw":raw,"generated_tokens":int(out.numel()),
                        "hit_token_cap":int(out.numel())>=MAX_OUTPUT,"seconds":time.monotonic()-t}
                append_record(root/"predictions.jsonl",{"partition":part,**record})
                records.append(record)
            metrics[part]=score(rows,records)
            stops[part]=sum(r["hit_token_cap"] for r in records)
            append_record(root/"progress.jsonl",{"stage":"partition_complete","partition":part,"metrics":metrics[part]})
    report={"model":MODEL,"revision":REVISION,"license":"apache-2.0","device":"cuda",
            "protocol":"omega-gpu-384-v1","partition_sha256":digest(groups),"max_output_tokens":MAX_OUTPUT,
            "metrics":metrics,"token_cap_hits":stops,"eligible_for_pilot_review":gate(metrics),
            "gpu_peak_allocated_bytes":torch.cuda.max_memory_allocated(),
            "training_performed":False,"external_validation":False,"automatic_promotion":False,
            "seconds":time.monotonic()-start}
    (root/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--confirm-evaluation",action="store_true")
    a=p.parse_args()
    if not a.confirm_evaluation:p.error("Explicit evaluation authorization required")
    print(json.dumps(run(a.output),indent=2))
