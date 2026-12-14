"""Prepare a real V3 recovery test from the private restored adapter.

Default is local preflight only: no API, upload, training or paid resources.
Paid execution requires a compatible retained A40, a native stop lease,
and explicit authorization. Never substitute the original on-pod adapter.
"""
import argparse
import hashlib
import io
from pathlib import Path
import re
import subprocess
import tarfile

from .logos_v3_offline_restore import inspect, tensor_digest
from .logos_v3_provider import ADAPTER_SHA, MANIFEST_SHA
from .logos_omega_gpu_exam import adapter_manifest
from .runpod_g6_operator import POD, MINUTES, policy, execute
from .runpod_guard import api
from .runpod_operator import MAX_BUNDLE


def restored_files(root):
    root=Path(root)
    result=inspect(root)
    if result["serialized_matches_pinned_runtime_digest"] is not True or result["tensors"]!=112 or result["parameters"]!=2523136:
        raise ValueError("Restored tensor identity mismatch")
    adapter=root/result["adapter"]
    manifest=adapter_manifest(adapter,MANIFEST_SHA)
    names=sorted(set(manifest)|{"manifest.json"})
    files={name:(adapter/name).read_bytes() for name in names}
    if hashlib.sha256(files["manifest.json"]).hexdigest()!=MANIFEST_SHA:
        raise ValueError("Manifest changed during preparation")
    if any(hashlib.sha256(files[name]).hexdigest()!=sha for name,sha in manifest.items()):
        raise ValueError("Restored files changed during preparation")
    return files


def pack(source,files):
    buffer=io.BytesIO()
    with tarfile.open(fileobj=buffer,mode="w:gz") as z:
        entries={"source.tar.gz":source}
        for name,data in files.items():
            if name not in {"manifest.json","adapter_config.json","adapter_model.safetensors","README.md"}:
                raise ValueError("Unexpected restored member")
            entries["adapter/"+name]=data
        for name,data in entries.items():
            m=tarfile.TarInfo(name)
            m.size=len(data);m.mode=0o600
            z.addfile(m,io.BytesIO(data))
    result=buffer.getvalue()
    if len(result)>MAX_BUNDLE:
        raise ValueError("Restored bundle exceeds transport limit")
    return result


def bundle(commit,root):
    if not re.fullmatch("[0-9a-f]{40}",commit):
        raise ValueError("Immutable commit required")
    if subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()!=commit:
        raise ValueError("Checkout must match reviewed commit")
    if subprocess.check_output(["git","status","--porcelain","--untracked-files=no"],text=True).strip():
        raise ValueError("Clean tracked checkout required")
    files=restored_files(root)
    source=subprocess.check_output(["git","archive","--format=tar.gz",commit,
                "super_professeur","tests/test_logos_v3_provider.py","pyproject.toml","scripts/runpod_g6_worker.sh"])
    return pack(source,files)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=Path.home()/"logos-v3-restored")
    p.add_argument("--commit",required=True)
    p.add_argument("--report",type=Path,default=Path("logos-restored-inference.xml"))
    p.add_argument("--confirm-paid-start",action="store_true")
    args=p.parse_args()
    if args.report.exists() or not args.report.parent.is_dir():
        p.error("New report path required")
    data=bundle(args.commit,args.root)
    print("Restored adapter verified:",ADAPTER_SHA,flush=True)
    print("Private transfer bundle:",len(data),"bytes; SHA-256:",hashlib.sha256(data).hexdigest(),flush=True)
    if not args.confirm_paid_start:
        print("LOCAL PREFLIGHT PASS; no network or GPU started",flush=True)
        return
    policy(api(POD),MINUTES)
    execute(data,args.report,restored=True)


if __name__=="__main__":
    main()
