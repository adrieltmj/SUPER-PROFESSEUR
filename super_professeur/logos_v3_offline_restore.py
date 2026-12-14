"""Offline verification of the externally restored pinned V3 adapter.

No Torch, downloads, inference, training or RunPod API calls.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct

from .logos_omega_gpu_exam import adapter_manifest
from .logos_v3_provider import ADAPTER_SHA, MANIFEST_SHA

DTYPES = {"F32": ("torch.float32", 4), "F16": ("torch.float16", 2),
          "BF16": ("torch.bfloat16", 2)}


def tensor_digest(path):
    raw = Path(path).read_bytes()
    if not 8 < len(raw) <= 64 * 1024**2:
        raise ValueError("Unexpected safetensors size")
    n = struct.unpack_from("<Q", raw)[0]
    if not 0 < n <= min(1024**2, len(raw)-8):
        raise ValueError("Invalid safetensors header length")
    header = json.loads(raw[8:8+n])
    if not isinstance(header, dict):
        raise ValueError("Invalid safetensors header")
    payload = memoryview(raw)[8+n:]
    h = hashlib.sha256()
    ranges = []
    count = 0
    for name, meta in sorted(header.items()):
        if name == "__metadata__":
            continue
        if not isinstance(meta, dict) or meta.get("dtype") not in DTYPES:
            raise ValueError("Unexpected tensor type")
        shape = meta.get("shape")
        offsets = meta.get("data_offsets")
        if not isinstance(shape,list) or not shape or len(shape)>8 or any(type(x) is not int or x<=0 for x in shape):
            raise ValueError("Invalid tensor shape")
        if not isinstance(offsets,list) or len(offsets)!=2 or any(type(x) is not int for x in offsets):
            raise ValueError("Invalid tensor offsets")
        start,end = offsets
        dtype,width = DTYPES[meta["dtype"]]
        size = math.prod(shape)
        if not 0<=start<end<=len(payload) or end-start!=size*width:
            raise ValueError("Tensor size mismatch")
        ranges.append((start,end))
        count += size
        h.update(name.encode()+b"\0"+dtype.encode()+b"\0"+str(tuple(shape)).encode()+b"\0")
        h.update(payload[start:end])
    cursor=0
    for start,end in sorted(ranges):
        if start!=cursor:
            raise ValueError("Overlapping or incomplete tensor storage")
        cursor=end
    if not ranges or cursor!=len(payload):
        raise ValueError("Incomplete tensor storage")
    return {"tensors":len(ranges),"parameters":count,"serialized_parameter_sha256":h.hexdigest()}


def inspect(root):
    root=Path(root)
    if not root.is_dir() or root.is_symlink():
        raise ValueError("Invalid restoration root")
    candidates=[p.parent for p in root.rglob("manifest.json") if p.is_file() and not p.is_symlink() and p.stat().st_size<=65536 and hashlib.sha256(p.read_bytes()).hexdigest()==MANIFEST_SHA]
    if len(candidates)!=1:
        raise ValueError("Exactly one pinned V3 manifest required")
    adapter=candidates[0]
    files=adapter_manifest(adapter,MANIFEST_SHA)
    result=tensor_digest(adapter/"adapter_model.safetensors")
    return {"protocol":"logos-v3-offline-restore-v1","adapter":str(adapter.relative_to(root)),
            "manifest_sha256":MANIFEST_SHA,"verified_manifest_files":len(files),
            **result,"serialized_matches_pinned_runtime_digest":result["serialized_parameter_sha256"]==ADAPTER_SHA,
            "file_identity_verified":True,"neural_inference_verified":False,
            "training_performed":False,"external_gate_passed":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=Path.home()/"logos-v3-restored")
    args=p.parse_args()
    print(json.dumps(inspect(args.root),indent=2))


if __name__=="__main__":
    main()
