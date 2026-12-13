"""Preparation V: offline artifact and host preflight for the 4B pilot.

No automatic download, model load, optimizer, GPU allocation or training.
A local hash inventory is not publisher authentication; require an external digest.
"""
import argparse
from hashlib import sha256
from importlib import metadata
import json
import os
from pathlib import Path
import platform
import re
import shutil
import stat
import struct
import sys
from .genesis_certificates import checksum,unique_object,reject_constant
from .sapiens_foundation_candidate import candidate,ARTIFACTS,MODEL_ID,REVISION

VERSION="sapiens-environment-preflight-v1"
GIB=2**30
PINS={"torch":"2.8.0+cu128","transformers":"4.57.6",
      "huggingface-hub":"0.36.2","safetensors":"0.8.0",
      "tokenizers":"0.22.2","numpy":"2.5.5","jinja2":"3.1.6"}
HEX=re.compile(r"[a-f0-9]{64}")
MAX_FILE=5*GIB
MAX_HEADER=16*1024*1024

def read_json(path,limit=MAX_HEADER):
    if path.stat().st_size>limit:raise ValueError("JSON size exceeds bound")
    return json.loads(path.read_text(encoding="utf-8"),object_pairs_hook=unique_object,parse_constant=reject_constant)

def regular(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected local regular artifact: "+path.name)
    info=path.stat()
    if not stat.S_ISREG(info.st_mode) or not 0<info.st_size<=MAX_FILE:
        raise ValueError("Artifact size or type outside bounds")
    return info.st_size

def digest_file(path):
    size=regular(path);h=sha256();seen=0
    with path.open("rb") as f:
        while block:=f.read(1024*1024):
            seen+=len(block)
            if seen>size:raise ValueError("Artifact changed during inspection")
            h.update(block)
    if seen!=size:raise ValueError("Artifact changed during inspection")
    return {"bytes":size,"sha256":h.hexdigest()}

def tensor_header(path):
    size=regular(path)
    with path.open("rb") as f:
        prefix=f.read(8)
        if len(prefix)!=8:raise ValueError("Truncated safetensors header")
        n=struct.unpack("<Q",prefix)[0]
        if not 2<=n<=MAX_HEADER or n+8>=size:raise ValueError("Invalid safetensors header length")
        head=json.loads(f.read(n).decode("utf-8"),object_pairs_hook=unique_object,parse_constant=reject_constant)
    if not isinstance(head,dict):raise ValueError("Invalid tensor header")
    tensors={};spans=[]
    for name,record in head.items():
        if name=="__metadata__":
            if not isinstance(record,dict) or any(not isinstance(v,str) for v in record.values()):raise ValueError("Invalid tensor metadata")
            continue
        if not isinstance(name,str) or not name or not isinstance(record,dict) or set(record)!={"dtype","shape","data_offsets"}:
            raise ValueError("Invalid tensor declaration")
        shape=record["shape"];offsets=record["data_offsets"]
        if record["dtype"]!="BF16" or not isinstance(shape,list) or len(shape)>8 or any(type(x) is not int or not 1<=x<=10**7 for x in shape):
            raise ValueError("Unexpected tensor dtype or shape")
        if not isinstance(offsets,list) or len(offsets)!=2 or any(type(x) is not int for x in offsets):raise ValueError("Invalid offsets")
        lo,hi=offsets
        count=1
        for dim in shape:count*=dim
        if not 0<=lo<hi<=size-8-n or hi-lo!=2*count:raise ValueError("Inconsistent tensor data size")
        tensors[name]=count;spans.append((lo,hi))
    end=0
    for lo,hi in sorted(spans):
        if lo!=end:raise ValueError("Overlapping or noncontiguous tensor data")
        end=hi
    if not tensors or end!=size-8-n:raise ValueError("Unexpected tensor payload size")
    return tensors

def inventory(directory):
    root=Path(directory)
    if root.is_symlink() or not root.is_dir():raise ValueError("Expected dedicated local model directory")
    if {p.name for p in root.iterdir()}!=set(ARTIFACTS):
        raise ValueError("Model directory must contain exactly the pinned allowlist")
    files={name:digest_file(root/name) for name in sorted(ARTIFACTS)}
    cfg=read_json(root/"config.json")
    if (cfg.get("model_type")!="qwen3" or cfg.get("num_hidden_layers")!=36
        or cfg.get("num_attention_heads")!=32 or cfg.get("num_key_value_heads")!=8
        or cfg.get("architectures")!=["Qwen3ForCausalLM"] or cfg.get("auto_map")):
        raise ValueError("Unexpected model architecture or remote code mapping")
    tok=read_json(root/"tokenizer_config.json")
    if tok.get("auto_map"):raise ValueError("Unexpected remote tokenizer code")
    index=read_json(root/"model.safetensors.index.json")
    weights=index.get("weight_map")
    shards={n for n in ARTIFACTS if n.endswith(".safetensors")}
    if not isinstance(weights,dict) or not weights or set(weights.values())!=shards:
        raise ValueError("Invalid shard index")
    actual={};count=0
    for shard in sorted(shards):
        for name,n in tensor_header(root/shard).items():
            if name in actual:raise ValueError("Duplicate tensor across shards")
            actual[name]=shard;count+=n
    if actual!=weights:raise ValueError("Tensor index differs from shard headers")
    if not 3_500_000_000<=count<=4_500_000_000:raise ValueError("Unexpected stored parameter count")
    license_text=(root/"LICENSE").read_text(encoding="utf-8")
    if "Apache License" not in license_text or "Version 2.0" not in license_text:
        raise ValueError("Expected Apache 2.0 license text")
    report={"protocol":VERSION,"model":MODEL_ID,"revision":REVISION,
            "configuration_sha256":checksum(candidate()),"files":files,
            "stored_tensor_elements":count,"tensor_count":len(actual),
            "stored_weight_bytes":2*count,"license_marker_present":True,
            "publisher_authenticity_verified":False}
    report["sha256"]=checksum(report)
    return report

def host(directory):
    versions={}
    for name in PINS:
        try:versions[name]=metadata.version(name)
        except metadata.PackageNotFoundError:versions[name]=None
    free=shutil.disk_usage(directory).free
    # Linux only; available memory is a snapshot, not a reservation.
    ram=None
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):ram=int(line.split()[1])*1024;break
    except (OSError,ValueError,IndexError):pass
    return {"python":platform.python_version(),"platform":platform.system(),"machine":platform.machine(),
            "versions":versions,"required_direct_versions":PINS.copy(),
            "checks":{"python_3_12":sys.version_info[:2]==(3,12),
                      "linux_x86_64":platform.system()=="Linux" and platform.machine()=="x86_64",
                      "direct_dependency_versions_match":versions==PINS,
                      "free_disk_at_least_30_gib":free>=30*GIB,
                      "available_ram_at_least_32_gib":ram is not None and ram>=32*GIB},
            "free_disk_bytes":free,"available_ram_bytes":ram,
            "gpu_probed":False,"full_environment_locked":False}

def audit(directory,expected_inventory_sha256=None):
    if expected_inventory_sha256 is not None and (not isinstance(expected_inventory_sha256,str) or not HEX.fullmatch(expected_inventory_sha256)):
        raise ValueError("Invalid externally retained inventory digest")
    model=inventory(directory)
    matched=expected_inventory_sha256 is not None and model["sha256"]==expected_inventory_sha256
    if expected_inventory_sha256 is not None and not matched:raise ValueError("Model inventory commitment mismatch")
    report={"protocol":VERSION,"model_inventory":model,"host":host(directory),
            "external_inventory_commitment_matched":matched,"publisher_authenticity_verified":False,
            "gpu_memory_measured":False,"tokenizer_preflight_passed":False,
            "checkpoint_restart_verified":False,"training_data_rights_approved":False,
            "technical_pilot_ready":False,"training_performed":False,"automatic_promotion":False,
            "limitations":["External digest must come from a trusted independent source; equality alone does not prove publisher identity.",
                           "Safetensors headers and SHA-256 hashes checked; no model or tokenizer loaded.",
                           "Direct package pins are not a complete transitive lock.",
                           "GPU compatibility, peak memory, tokenization and restart remain unmeasured."]}
    report["sha256"]=checksum(report);return report

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("directory",type=Path)
    p.add_argument("--expected-inventory-sha256");p.add_argument("--output",type=Path,required=True)
    args=p.parse_args();r=audit(args.directory,args.expected_inventory_sha256)
    with args.output.open("x",encoding="utf-8") as f:json.dump(r,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(json.dumps(r,ensure_ascii=False,indent=2));return 0

if __name__=="__main__":raise SystemExit(main())
