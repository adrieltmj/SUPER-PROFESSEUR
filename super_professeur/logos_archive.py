"""Read-only inventory of the historical LOGOS V3 archive.

Never extracts, deserializes model objects, downloads, or activates weights.
The pinned archive commitment comes from the previous backup report.
"""
import argparse
import hashlib
import json
import re
import stat
import struct
import zipfile
from pathlib import Path, PurePosixPath

ARCHIVE_SHA256="5aafad77dacbfd6b6e77604a90810bf3aed85721b74adaf755e2cfee35e01b93"
ARCHIVE_BYTES=118416619
FILE_COUNT=59
MAX_TOTAL=2_000_000_000
MAX_HEADER=4_000_000
MAX_ENTRIES=1000

def sha256(stream):
    h=hashlib.sha256()
    for chunk in iter(lambda:stream.read(1024*1024),b""):
        h.update(chunk)
    return h.hexdigest()

def safe_member(info):
    name=info.filename
    p=PurePosixPath(name)
    mode=(info.external_attr>>16)&0o170000
    if (not name or len(name)>512 or "\\" in name or p.is_absolute()
        or any(x in ("",".","..") for x in name.rstrip("/").split("/"))
        or ":" in name or any(ord(c)<32 for c in name)
        or mode not in (0,stat.S_IFREG,stat.S_IFDIR) or info.flag_bits&1):
        raise ValueError("Unsafe archive member")
    return name.rstrip("/").casefold()

def unique_object(pairs):
    obj={}
    for k,v in pairs:
        if k in obj:raise ValueError("Duplicate JSON field")
        obj[k]=v
    return obj

def safetensor_header(z,info):
    with z.open(info) as f:
        raw=f.read(8)
        if len(raw)!=8:raise ValueError("Missing safetensors header")
        n=struct.unpack("<Q",raw)[0]
        if not 2<=n<=MAX_HEADER or n>info.file_size-8:raise ValueError("Invalid header size")
        data=json.loads(f.read(n),object_pairs_hook=unique_object)
    if not isinstance(data,dict):raise ValueError("Invalid safetensors header")
    meta=data.pop("__metadata__",{})
    if not isinstance(meta,dict) or any(not isinstance(v,str) for v in meta.values()):
        raise ValueError("Invalid metadata")
    spans=[]
    params=0
    sizes={"BOOL":1,"U8":1,"I8":1,"F8_E4M3":1,"F8_E5M2":1,"I16":2,"U16":2,"F16":2,"BF16":2,"I32":4,"U32":4,"F32":4,"I64":8,"U64":8,"F64":8}
    for name,entry in data.items():
        if not isinstance(entry,dict) or set(entry)!={"dtype","shape","data_offsets"}:raise ValueError("Invalid tensor descriptor")
        dtype,shape,offsets=entry["dtype"],entry["shape"],entry["data_offsets"]
        if not isinstance(dtype,str) or dtype not in sizes or not isinstance(shape,list) or len(shape)>16 or any(type(x) is not int or not 0<=x<=10**9 for x in shape):raise ValueError("Unsupported tensor shape or dtype")
        if not isinstance(offsets,list) or len(offsets)!=2 or any(type(x) is not int for x in offsets):raise ValueError("Invalid offsets")
        a,b=offsets
        count=1
        for x in shape:count*=x
        if not 0<=a<=b<=info.file_size-8-n or b-a!=count*sizes[dtype]:raise ValueError("Tensor byte size mismatch")
        spans.append((a,b));params+=count
    cursor=0
    for a,b in sorted(spans):
        if a!=cursor:raise ValueError("Overlapping or discontinuous tensor data")
        cursor=b
    if not data or cursor!=info.file_size-8-n:raise ValueError("Unindexed tensor data")
    return {"tensor_count":len(data),"stored_elements":params,"metadata_keys":sorted(meta)}

def inspect_archive(path,expected_sha256=ARCHIVE_SHA256,expected_bytes=ARCHIVE_BYTES,expected_files=FILE_COUNT):
    path=Path(path)
    if not re.fullmatch(r"[0-9a-f]{64}",expected_sha256):raise ValueError("Invalid commitment")
    with path.open("rb") as raw:
        raw.seek(0,2)
        if raw.tell()!=expected_bytes:raise ValueError("Archive size mismatch")
        raw.seek(0)
        actual=sha256(raw)
        if actual!=expected_sha256:raise ValueError("Archive SHA-256 mismatch")
        raw.seek(0)
        with zipfile.ZipFile(raw) as z:
            infos=z.infolist()
            if len(infos)>MAX_ENTRIES:raise ValueError("Too many archive entries")
            seen=set();files=[]
            for info in infos:
                key=safe_member(info)
                if key in seen:raise ValueError("Duplicate archive path")
                seen.add(key)
                if not info.is_dir():files.append(info)
            if len(files)!=expected_files or sum(i.file_size for i in files)>MAX_TOTAL:raise ValueError("Archive count or size mismatch")
            rows=[]
            for info in files:
                with z.open(info) as f:checksum=sha256(f)
                name=info.filename
                row={"path":name,"bytes":info.file_size,"sha256":checksum}
                if name.lower().endswith(".safetensors"):
                    row["safetensors"]=safetensor_header(z,info)
                rows.append(row)
    configs=[r["path"] for r in rows if PurePosixPath(r["path"]).name in ("config.json","adapter_config.json")]
    tokenizers=[r["path"] for r in rows if PurePosixPath(r["path"]).name in ("tokenizer.json","tokenizer_config.json","tokenizer.model")]
    return {"archive_sha256":actual,"file_count":len(rows),"archive_integrity_verified":True,
            "files":rows,"config_paths":configs,"tokenizer_paths":tokenizers,
            "base_checkpoint_verified":False,"architecture_compatible":False,
            "adapter_compatible":False,"live_inference_verified":False,"release_ready":False,
            "automatic_promotion":False,"scope":"read-only archive inventory; not a model compatibility or qualification certificate"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    result=inspect_archive(a.archive)
    with a.output.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2,ensure_ascii=False)
    print(json.dumps({k:v for k,v in result.items() if k!="files"},indent=2))
    return 0

if __name__=="__main__":raise SystemExit(main())
