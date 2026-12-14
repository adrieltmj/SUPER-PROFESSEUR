"""Recover archived diagnostic and inspect the complete cached 7B model.

Read-only on original evidence and model cache. No download, GPU allocation
or weight modifications. Output is a new evidence directory.
"""
import argparse
import json
from pathlib import Path
from .logos_omega_gpu_diagnostic import MODEL,REVISION
from .logos_omega_gpu_review import read,prepare
from .logos_omega_gpu_preflight import preflight
from .logos_omega_gpu_train import write_json

EXPECTED_BYTES=15231271888
EXPECTED_SHARDS=4

def shard_manifest(snapshot,*,expected_bytes=EXPECTED_BYTES,expected_shards=EXPECTED_SHARDS):
    root=Path(snapshot)
    index=json.loads((root/"model.safetensors.index.json").read_text(encoding="utf-8"))
    weights=index.get("weight_map")
    if not isinstance(weights,dict) or not weights or any(type(k) is not str or not k for k in weights):
        raise ValueError("Invalid weight index")
    names=set(weights.values())
    if len(names)!=expected_shards or any(type(n) is not str or Path(n).name!=n or not n.endswith(".safetensors") for n in names):
        raise ValueError("Unexpected shard layout")
    files={}
    for name in sorted(names):
        p=root/name
        if not p.is_file() or p.stat().st_size<=0:
            raise ValueError("Missing model shard: "+name)
        files[name]={"bytes":p.stat().st_size,"expected_tensors":sum(v==name for v in weights.values())}
    if sum(v["bytes"] for v in files.values())!=expected_bytes:
        raise ValueError("Cached model size mismatch")
    return weights,files

def recover(predictions,report,output):
    raw,rsha=read(predictions);rep,psha=read(report)
    records=[json.loads(l) for l in raw.splitlines() if l.strip()]
    original=json.loads(rep)
    proposal=prepare(records,original)
    from huggingface_hub import snapshot_download
    from safetensors import safe_open
    from transformers import AutoTokenizer,AutoConfig
    snapshot=Path(snapshot_download(MODEL,revision=REVISION,local_files_only=True,token=False))
    if snapshot.name!=REVISION:
        raise ValueError("Unexpected snapshot identity")
    weights,files=shard_manifest(snapshot)
    for name in files:
        with safe_open(str(snapshot/name),framework="pt",device="cpu") as f:
            keys=set(f.keys())
            if keys!={k for k,v in weights.items() if v==name}:
                raise ValueError("Shard tensor index mismatch: "+name)
    opts={"revision":REVISION,"local_files_only":True,"trust_remote_code":False,"token":False}
    config=AutoConfig.from_pretrained(MODEL,**opts)
    tokenizer=AutoTokenizer.from_pretrained(MODEL,**opts)
    if config.model_type!="qwen2" or not tokenizer.chat_template:
        raise ValueError("Unexpected model or tokenizer")
    plan=preflight(records,original,tokenizer)
    root=Path(output);root.mkdir(parents=True,exist_ok=False)
    write_json(root/"review.json",proposal)
    write_json(root/"preflight.json",plan)
    for name,data in (("predictions.jsonl",raw),("diagnostic-report.json",rep)):
        with (root/name).open("xb") as f:
            f.write(data);f.flush()
            import os
            os.fsync(f.fileno())
    summary={"model":MODEL,"revision":REVISION,"source_sha256":{"predictions":rsha,"report":psha},
             "cache_shards":files,"cache_bytes":sum(v["bytes"] for v in files.values()),
             "tensor_index_verified":True,"full_weight_hash_verified":False,
             "metrics":{p:v["metrics"] for p,v in proposal["review"]["partitions"].items()},
             "error_categories":{p:v["categories"] for p,v in proposal["review"]["partitions"].items()},
             "token_cap_hits":{p:v["token_cap_hits"] for p,v in proposal["review"]["partitions"].items()},
             "preflight":{k:v for k,v in plan.items() if k!="examples_tokenized"},
             "training_performed":False,"automatic_promotion":False}
    write_json(root/"report.json",summary)
    return summary

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--predictions",required=True,type=Path)
    p.add_argument("--report",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    print(json.dumps(recover(a.predictions,a.report,a.output),ensure_ascii=False,indent=2))

if __name__=="__main__":main()
