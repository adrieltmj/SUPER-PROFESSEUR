"""Pinned publisher manifest and explicit local artifact acquisition.

Default operation retrieves metadata only, no weights. Fetch is an explicitly
confirmed local disk operation; it never allocates compute or trains a model.
"""
import argparse
from hashlib import sha1,sha256
import json
import os
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
from .genesis_certificates import checksum
from .sapiens_foundation_candidate import ARTIFACTS,MODEL_ID,REVISION,candidate
from .sapiens_environment import inventory,regular,read_json,GIB,MAX_FILE

VERSION="sapiens-publisher-model-manifest-v1"
MIN_WEIGHT_BYTES=7_000_000_000
MAX_TOTAL=9*GIB
MAX_METADATA=20*1024*1024
HEX40=re.compile(r"[a-f0-9]{40}")
HEX64=re.compile(r"[a-f0-9]{64}")

def matches(value,pattern):
    return isinstance(value,str) and bool(pattern.fullmatch(value))

def field(obj,name):
    return obj.get(name) if isinstance(obj,dict) else getattr(obj,name,None)

def manifest_from_info(info):
    if field(info,"sha")!=REVISION:raise ValueError("Publisher revision mismatch")
    siblings={}
    for s in field(info,"siblings") or []:
        n=field(s,"rfilename")
        if n in siblings:raise ValueError("Duplicate publisher file")
        siblings[n]=s
    if not set(ARTIFACTS)<=siblings.keys():raise ValueError("Publisher artifact missing")
    files={}
    for n in sorted(ARTIFACTS):
        s=siblings[n];size=field(s,"size");lfs=field(s,"lfs")
        if type(size) is not int or not 0<size<=MAX_FILE:raise ValueError("Invalid publisher file size")
        if lfs:
            digest=field(lfs,"sha256")
            if not matches(digest,HEX64) or field(lfs,"size")!=size:raise ValueError("Invalid LFS metadata")
            files[n]={"bytes":size,"algorithm":"sha256","digest":digest}
        else:
            digest=field(s,"blob_id")
            if n.endswith(".safetensors") or not matches(digest,HEX40):raise ValueError("Missing expected file digest")
            files[n]={"bytes":size,"algorithm":"git-blob-sha1","digest":digest}
    payload={"protocol":VERSION,"model":MODEL_ID,"revision":REVISION,
             "configuration_sha256":checksum(candidate()),"files":files}
    validate_payload(payload)
    return {**payload,"sha256":checksum(payload)}

def validate_payload(p):
    if not isinstance(p,dict) or set(p)!={"protocol","model","revision","configuration_sha256","files"}:
        raise ValueError("Invalid manifest fields")
    if (p["protocol"]!=VERSION or p["model"]!=MODEL_ID or p["revision"]!=REVISION
        or p["configuration_sha256"]!=checksum(candidate())):raise ValueError("Manifest model binding mismatch")
    files=p["files"]
    if not isinstance(files,dict) or set(files)!=set(ARTIFACTS):raise ValueError("Manifest allowlist mismatch")
    for n,r in files.items():
        if not isinstance(r,dict) or set(r)!={"bytes","algorithm","digest"} or type(r["bytes"]) is not int or not 0<r["bytes"]<=MAX_FILE:
            raise ValueError("Invalid file metadata")
        alg=r["algorithm"]
        if alg not in ("sha256","git-blob-sha1") or not matches(r["digest"],HEX64 if alg=="sha256" else HEX40):
            raise ValueError("Invalid file digest")
        if n.endswith(".safetensors") and alg!="sha256":raise ValueError("Weights require LFS SHA-256")
    weights=sum(r["bytes"] for n,r in files.items() if n.endswith(".safetensors"))
    other=sum(r["bytes"] for n,r in files.items() if not n.endswith(".safetensors"))
    if weights<MIN_WEIGHT_BYTES or other>MAX_METADATA or weights+other>MAX_TOTAL:raise ValueError("Manifest byte budget exceeded")
    return weights+other

def validate_manifest(m,expected_sha256):
    if not isinstance(m,dict) or not matches(expected_sha256,HEX64) or m.get("sha256")!=expected_sha256:
        raise ValueError("Manifest commitment missing or mismatched")
    payload={k:v for k,v in m.items() if k!="sha256"}
    if checksum(payload)!=expected_sha256:raise ValueError("Manifest commitment mismatch")
    return validate_payload(payload)

def publisher_manifest():
    os.environ["HF_HUB_DISABLE_TELEMETRY"]="1";os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"]="1"
    from huggingface_hub import HfApi
    return manifest_from_info(HfApi().model_info(MODEL_ID,revision=REVISION,files_metadata=True,token=False,timeout=30))

def verify_file(path,record):
    size=regular(path)
    if size!=record["bytes"]:raise ValueError("File size mismatch: "+path.name)
    h=sha256();git=sha1(b"blob "+str(size).encode()+b"\0");count=0
    with path.open("rb") as f:
        while block:=f.read(1024*1024):
            count+=len(block)
            if count>size:raise ValueError("File changed during verification")
            h.update(block);git.update(block)
    observed=h.hexdigest() if record["algorithm"]=="sha256" else git.hexdigest()
    if count!=size or observed!=record["digest"]:raise ValueError("Publisher digest mismatch: "+path.name)
    return {"bytes":size,"sha256":h.hexdigest()}

def fetch_local(manifest,expected_sha256,destination):
    total=validate_manifest(manifest,expected_sha256)
    destination=Path(destination)
    if destination.exists() or destination.is_symlink():raise ValueError("Destination already exists")
    parent=destination.parent
    if not parent.is_dir() or parent.is_symlink():raise ValueError("Expected existing local parent directory")
    if shutil.disk_usage(parent).free<max(30*GIB,2*total):raise ValueError("Insufficient disk for verified acquisition")
    # Ensure the reviewed manifest still equals publisher metadata at the pinned revision.
    if publisher_manifest()!=manifest:raise ValueError("Publisher metadata changed")
    from huggingface_hub import hf_hub_download
    with TemporaryDirectory(prefix=".sapiens-acquire-",dir=parent) as tmp:
        staging=Path(tmp)/"model";staging.mkdir()
        checked={}
        for name in sorted(ARTIFACTS):
            local=Path(hf_hub_download(MODEL_ID,filename=name,revision=REVISION,
                       local_dir=staging,token=False,etag_timeout=30))
            if local.resolve()!=(staging/name).resolve():raise ValueError("Unexpected download location")
            checked[name]=verify_file(staging/name,manifest["files"][name])
        cache=staging/".cache"
        if cache.exists():
            if cache.is_symlink() or not cache.is_dir():raise ValueError("Unexpected cache type")
            shutil.rmtree(cache)
        local_inventory=inventory(staging)
        if local_inventory["files"]!=checked:raise ValueError("Inventory changed after publisher verification")
        if destination.exists() or destination.is_symlink():raise ValueError("Destination appeared during acquisition")
        staging.rename(destination)
    result={"protocol":VERSION,"publisher_manifest_sha256":expected_sha256,
            "model_inventory_sha256":local_inventory["sha256"],"model_inventory":local_inventory,
            "publisher_files_matched":True,"weights_acquired":True,"training_performed":False,
            "technical_pilot_ready":False,"automatic_promotion":False}
    return {**result,"sha256":checksum(result)}

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="command",required=True)
    m=sub.add_parser("manifest");m.add_argument("--output",type=Path,required=True)
    f=sub.add_parser("fetch");f.add_argument("manifest",type=Path);f.add_argument("destination",type=Path)
    f.add_argument("--expected-manifest-sha256",required=True)
    f.add_argument("--confirm-local-weight-download",action="store_true",required=True)
    f.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    if args.output.exists() or args.output.is_symlink():p.error("Report already exists")
    if args.command=="manifest":result=publisher_manifest()
    else:result=fetch_local(read_json(args.manifest),args.expected_manifest_sha256,args.destination)
    with args.output.open("x",encoding="utf-8") as out:json.dump(result,out,indent=2,allow_nan=False)
    print(json.dumps(result,indent=2,allow_nan=False))
    return 0

if __name__=="__main__":raise SystemExit(main())
