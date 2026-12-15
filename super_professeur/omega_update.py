"""Offline release verification with an independently provisioned Ed25519 public key.
No download, extraction, installation or executable invocation."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from .science import canonical

PLATFORMS=("windows","linux","macos","android","python")
MAX_ARTIFACT=2*1024**3
def version(value):
    if not isinstance(value,str) or not re.fullmatch(r"(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})",value):
        raise ValueError("Expected numeric release version")
    return tuple(map(int,value.split(".")))

def validate(manifest):
    keys={"schema","version","platform","filename","bytes","sha256","commit"}
    if not isinstance(manifest,dict) or set(manifest)!=keys or manifest["schema"]!="omega-release-v1":raise ValueError("Unknown manifest schema")
    version(manifest["version"])
    if manifest["platform"] not in PLATFORMS or not isinstance(manifest["filename"],str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,159}",manifest["filename"]):raise ValueError("Invalid artifact name/platform")
    if type(manifest["bytes"]) is not int or not 0<manifest["bytes"]<=MAX_ARTIFACT:raise ValueError("Invalid artifact size")
    for k,n in (("sha256",64),("commit",40)):
        if not isinstance(manifest[k],str) or not re.fullmatch(r"[0-9a-f]{"+str(n)+"}",manifest[k]):raise ValueError("Invalid manifest digest")
    return canonical(manifest).encode("utf-8")

def verify(manifest,signature,public_key,artifact,*,installed_version,platform):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    from cryptography.exceptions import InvalidSignature
    payload=validate(manifest)
    if not isinstance(public_key,bytes) or len(public_key)!=32 or not isinstance(signature,bytes) or len(signature)!=64:raise ValueError("Invalid key or signature")
    try:Ed25519PublicKey.from_public_bytes(public_key).verify(signature,payload)
    except InvalidSignature as exc:raise ValueError("Release signature rejected") from exc
    if manifest["platform"]!=platform or version(manifest["version"])<=version(installed_version):raise ValueError("Wrong platform or non-increasing version")
    p=Path(artifact)
    if p.name!=manifest["filename"] or p.is_symlink() or not p.is_file():raise ValueError("Expected named regular artifact")
    h=hashlib.sha256();size=0
    with p.open("rb") as f:
        for chunk in iter(lambda:f.read(1024**2),b""):
            size+=len(chunk)
            if size>manifest["bytes"]:raise ValueError("Artifact size mismatch")
            h.update(chunk)
    if size!=manifest["bytes"] or h.hexdigest()!=manifest["sha256"]:raise ValueError("Artifact integrity mismatch")
    return {"signature_verified":True,"artifact_sha256":h.hexdigest(),"version":manifest["version"],"platform":platform,
            "key_fingerprint":hashlib.sha256(public_key).hexdigest(),"installed":False,"publication_authorized":False,
            "scope":"verified_file_at_read_time_only","operator_key_trust_required":True}

def read_small(path,limit):
    p=Path(path)
    if p.is_symlink() or not p.is_file():raise ValueError("Trusted regular file required")
    with p.open("rb") as f:data=f.read(limit+1)
    if len(data)>limit:raise ValueError("Metadata exceeds budget")
    return data

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest");p.add_argument("signature");p.add_argument("trusted_public_key");p.add_argument("artifact")
    p.add_argument("--installed",required=True);p.add_argument("--platform",choices=PLATFORMS,required=True)
    a=p.parse_args()
    print(json.dumps(verify(json.loads(read_small(a.manifest,8192)),read_small(a.signature,64),read_small(a.trusted_public_key,32),a.artifact,installed_version=a.installed,platform=a.platform),indent=2))
if __name__=="__main__":main()
