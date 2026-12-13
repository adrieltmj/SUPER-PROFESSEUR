"""Real tokenizer diagnostic for the pinned foundation candidate, without weights.

Only a small explicit publisher-file allowlist may be downloaded. No inference,
GPU, corpus training authorization or evaluation independence is claimed.
"""
import argparse
from hashlib import sha1,sha256
from importlib import metadata
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from .genesis_certificates import checksum
from .sapiens_foundation_candidate import MODEL_ID,REVISION,MAX_SEQUENCE,MAX_GENERATION
from .sapiens_scientific_curriculum import generate,validate
from .sapiens_sft_rehearsal import prepare
from .sapiens_environment import PINS

VERSION="sapiens-qwen-tokenizer-preflight-v1"
FILES=("LICENSE","config.json","merges.txt","tokenizer.json","tokenizer_config.json","vocab.json")
MAX_FILE=16*1024*1024
MAX_TOTAL=20*1024*1024

def verify_blob(raw,*,size,blob_id,lfs_sha256=None):
    if type(size) is not int or not 0<size<=MAX_FILE or len(raw)!=size:
        raise ValueError("Publisher artifact size mismatch")
    local=sha256(raw).hexdigest()
    if lfs_sha256 is not None:
        if local!=lfs_sha256:raise ValueError("LFS SHA-256 mismatch")
    else:
        # Git object identity, not SHA-256 of the payload.
        git=sha1(b"blob "+str(size).encode()+b"\0"+raw).hexdigest()
        if git!=blob_id:raise ValueError("Git blob identity mismatch")
    return {"bytes":size,"sha256":local,"publisher_object_verified":True}

def source_files(destination):
    os.environ["HF_HUB_DISABLE_TELEMETRY"]="1"
    os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"]="1"
    from huggingface_hub import HfApi,hf_hub_download
    info=HfApi().model_info(MODEL_ID,revision=REVISION,files_metadata=True,token=False,timeout=30)
    if info.sha!=REVISION:raise ValueError("Publisher revision mismatch")
    siblings={s.rfilename:s for s in info.siblings}
    if not set(FILES)<=siblings.keys():raise ValueError("Publisher tokenizer files missing")
    chosen=[siblings[n] for n in FILES]
    if any(type(s.size) is not int or not 0<s.size<=MAX_FILE for s in chosen) or sum(s.size for s in chosen)>MAX_TOTAL:
        raise ValueError("Tokenizer download budget exceeded")
    records={}
    for name in FILES:
        s=siblings[name]
        path=Path(hf_hub_download(MODEL_ID,filename=name,revision=REVISION,token=False,etag_timeout=30))
        if path.stat().st_size!=s.size:raise ValueError("Downloaded size mismatch")
        raw=path.read_bytes()
        lfs=s.lfs
        lfs_sha=(lfs.get("sha256") if isinstance(lfs,dict) else lfs.sha256) if lfs else None
        if lfs and not lfs_sha:raise ValueError("Missing LFS digest")
        records[name]=verify_blob(raw,size=s.size,blob_id=s.blob_id,lfs_sha256=lfs_sha)
        with (destination/name).open("xb") as f:f.write(raw)
    if "Apache License" not in (destination/"LICENSE").read_text(encoding="utf-8"):
        raise ValueError("Unexpected publisher license text")
    return records

def prompt_ids(tokenizer,prompt):
    ids=tokenizer.apply_chat_template([{"role":"user","content":prompt}],tokenize=True,add_generation_prompt=True)
    if not isinstance(ids,list) or not ids or any(type(x) is not int or x<0 for x in ids):
        raise ValueError("Invalid tokenizer prompt IDs")
    if len(ids)+MAX_GENERATION>MAX_SEQUENCE:raise ValueError("Prompt plus generation exceeds context budget")
    return ids

def measure(tokenizer,rows):
    encoded,report=prepare(tokenizer,rows)
    splits={}
    for name,group in rows.items():
        lengths=[len(prompt_ids(tokenizer,r["prompt"])) for r in group]
        splits[name]={"count":len(group),"minimum_prompt_tokens":min(lengths),"maximum_prompt_tokens":max(lengths)}
    lengths=[sum(t!=-100 for t in labels) for _,labels in encoded]
    return {"training_encoding":report,"prompt_lengths":splits,
            "minimum_completion_tokens":min(lengths),"maximum_completion_tokens":max(lengths),
            "all_training_completions_roundtrip":True,
            "reserved_answers_tokenized_for_training":False,
            "no_truncation":True,"context_budget":MAX_SEQUENCE,"generation_budget":MAX_GENERATION}

def check_dependencies():
    required=("transformers","huggingface-hub","tokenizers","jinja2","safetensors","numpy")
    versions={}
    for name in required:
        try:versions[name]=metadata.version(name)
        except metadata.PackageNotFoundError as exc:
            raise RuntimeError("Missing tokenizer dependency: "+name) from exc
        if versions[name]!=PINS[name]:
            raise RuntimeError("Tokenizer dependency version mismatch: "+name)
    return versions

def run():
    versions=check_dependencies()
    with TemporaryDirectory() as tmp:
        root=Path(tmp);files=source_files(root)
        os.environ["HF_HUB_OFFLINE"]="1";os.environ["TRANSFORMERS_OFFLINE"]="1"
        from transformers import AutoTokenizer
        tokenizer=AutoTokenizer.from_pretrained(str(root),local_files_only=True,trust_remote_code=False)
        rows=generate();manifest=validate(rows)
        measures=measure(tokenizer,rows)
        report={"protocol":VERSION,"model":MODEL_ID,"revision":REVISION,
                "publisher_files":files,"downloaded_bytes":sum(r["bytes"] for r in files.values()),
                "dependencies":versions,
                "corpus_manifest_sha256":manifest["sha256"],"measurements":measures,
                "tokenizer_preflight_passed":True,"model_weights_downloaded":False,
                "model_inference_performed":False,"training_performed":False,
                "training_rights_approved":False,"independent_validation":False,
                "technical_pilot_ready":False,"automatic_promotion":False}
    report["sha256"]=checksum(report)
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--allow-tokenizer-download",action="store_true",required=True)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    if args.output.exists():p.error("Output already exists")
    r=run()
    with args.output.open("x",encoding="utf-8") as f:json.dump(r,f,indent=2,allow_nan=False)
    print(json.dumps(r,indent=2,allow_nan=False))
    return 0

if __name__=="__main__":raise SystemExit(main())
