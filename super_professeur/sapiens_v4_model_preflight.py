"""Explicit read-only V4 full-model preflight: no optimizer, no training."""
import argparse
from pathlib import Path
from .sapiens_curriculum import digest
from .sapiens_independent import read
from .sapiens_training import MODEL,REVISION,MAX_LENGTH,encode,score,tensor_digest
from .sapiens_v3_preflight import lineage
from .sapiens_v3_runner import resource_check,restore,write
from .sapiens_v4_rehearsal import corpus,plan,validate
from .sapiens_v4_evidence import generate,commitments
from .sapiens_v4_runner import ordered_rows,tensors

def check_encoding(tokenizer,rows):
    longest=0;negatives=0;total=0
    for row in rows:
        variants=[row]
        if "rejected" in row:
            if not score(row["chosen"],row)["correct"] or not score(row["rejected"],row)["candidate"] or score(row["rejected"],row)["correct"]:
                raise ValueError("Invalid contrastive pair")
            variants.append({**row,"chosen":row["rejected"]});negatives+=1
        for variant in variants:
            ids,labels=encode(tokenizer,variant)
            if len(ids)!=len(labels) or not 0<len(ids)<=MAX_LENGTH or labels[-1]!=tokenizer.eos_token_id or all(x==-100 for x in labels):
                raise ValueError("Invalid tokenization")
            longest=max(longest,len(ids));total+=1
    return {"positive_examples":len(rows),"negative_examples":negatives,"encoded_examples":total,"max_encoded_tokens":longest}

def execute(source,output,allow_download=False):
    from .sapiens_cpu import CPUModel
    resources=resource_check()
    initial,arithmetic,previous=(read(source/p) for p in ("initial.json","arithmetic.json","training.json"))
    hashes=lineage(initial,arithmetic,previous)
    sources=corpus();batches=plan();schedule=validate(batches)
    rows=ordered_rows(sources,batches);splits=generate(sources)
    cpu=CPUModel(MODEL,REVISION,allow_download)
    adapters=restore(cpu,source/"adapter.safetensors",previous)
    frozen={n:p for n,p in cpu.model.named_parameters() if not p.requires_grad}
    before=tensor_digest(adapters);base=tensor_digest(frozen)
    if before!=hashes["v3_final"] or base!=previous["base_after_sha256"]:raise ValueError("Wrong restored state")
    encoded=check_encoding(cpu.tokenizer,rows)
    pad=cpu.tokenizer.pad_token_id
    if pad is None:pad=cpu.tokenizer.eos_token_id
    # The longest actual supervised example exercises the intended model interface
    # without backpropagation, optimizer creation or parameter updates.
    batch=[max((encode(cpu.tokenizer,r) for r in rows),key=lambda x:len(x[0]))]
    inputs,labels,mask=tensors(cpu.torch,batch,pad)
    cpu.model.eval()
    with cpu.torch.inference_mode():
        result=cpu.model(input_ids=inputs,labels=labels,attention_mask=mask,use_cache=False)
        if not bool(cpu.torch.isfinite(result.loss)):raise RuntimeError("Nonfinite inference loss")
        loss=float(result.loss)
    if before!=tensor_digest(adapters) or base!=tensor_digest(frozen):raise RuntimeError("Preflight modified parameters")
    result={"model":MODEL,"revision":REVISION,"resources":resources,"schedule":schedule,
            "ordered_rows_sha256":digest(rows),"suite_commitments":commitments(splits),"tokenizer":encoded,
            "adapter_sha256":before,"base_sha256":base,"trainable_parameters":sum(p.numel() for p in adapters.values()),
            "frozen_parameters":sum(p.numel() for p in frozen.values()),"forward_loss":loss,
            "forward_pass_verified":True,"parameters_unchanged":True,"optimizer_steps":0,
            "training_performed":False,"independent_validation":False,"release_ready":False}
    write(output,result);return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--confirm",choices=("PREFLIGHT-V4",),required=True)
    p.add_argument("--allow-download",action="store_true")
    a=p.parse_args();execute(a.source,a.output,a.allow_download)

if __name__=="__main__":main()
