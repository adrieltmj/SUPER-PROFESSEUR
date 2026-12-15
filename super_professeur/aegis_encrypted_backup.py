"""Operator-only authenticated encrypted snapshots, bounded to 32 MiB plaintext."""
import argparse
import getpass
import hashlib
import json
import os
from pathlib import Path
import tempfile
from .titan_backup import backup,restore,sha,source

MAGIC=b"SP-AEGIS-AES256GCM-1\n"
MAX_PLAIN=32*1024**2
MAX_ENVELOPE=MAX_PLAIN+len(MAGIC)+12+16

def cipher(key):
    if not isinstance(key,bytes) or len(key)!=32:raise ValueError("Exactly 32 random secret bytes required")
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    return AESGCM(key)

def read(path,limit):
    p=Path(path)
    if p.is_symlink() or not p.is_file():raise ValueError("Trusted regular file required")
    with p.open("rb") as f:data=f.read(limit+1)
    if not data or len(data)>limit:raise ValueError("File exceeds encrypted backup budget")
    return data

def write_new(path,data):
    p=Path(path)
    if any(os.path.lexists(str(p)+s) for s in ("","-wal","-shm","-journal")):raise FileExistsError("Destination or sidecar exists")
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(data);f.flush();os.fsync(f.fileno())
    except BaseException:
        p.unlink(missing_ok=True);raise

def encrypt(database,destination,key):
    aes=cipher(key)
    with tempfile.TemporaryDirectory(prefix="aegis-") as temp:
        snapshot=Path(temp)/"snapshot.sqlite"
        backup(database,snapshot)
        plain=read(snapshot,MAX_PLAIN)
        nonce=os.urandom(12)
        data=MAGIC+nonce+aes.encrypt(nonce,plain,MAGIC)
        write_new(destination,data)
    return {"encrypted":True,"algorithm":"AES-256-GCM","bytes":len(data),
            "sha256":hashlib.sha256(data).hexdigest(),"destination_overwritten":False,
            "temporary_plaintext_used":True,"key_stored":False}

def decrypt_restore(envelope,destination,key):
    aes=cipher(key)
    from cryptography.exceptions import InvalidTag
    raw=read(envelope,MAX_ENVELOPE)
    if not raw.startswith(MAGIC) or len(raw)<=len(MAGIC)+28:raise ValueError("Invalid encrypted backup")
    offset=len(MAGIC)
    try:plain=aes.decrypt(raw[offset:offset+12],raw[offset+12:],MAGIC)
    except InvalidTag as exc:raise ValueError("Backup authentication failed") from exc
    if not 0<len(plain)<=MAX_PLAIN:raise ValueError("Decrypted snapshot exceeds budget")
    with tempfile.TemporaryDirectory(prefix="aegis-") as temp:
        p=Path(temp)/"snapshot.sqlite";write_new(p,plain)
        result=restore(p,destination,sha(p))
    return result|{"encrypted_source_authenticated":True,"restored_database_encrypted":False,
                   "temporary_plaintext_used":True,"key_stored":False}

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("action",choices=("encrypt","restore"))
    parser.add_argument("source");parser.add_argument("destination")
    args=parser.parse_args()
    try:key=bytes.fromhex(getpass.getpass("Backup key (64 hex characters): "))
    except ValueError:parser.error("Invalid hex key")
    result=(encrypt if args.action=="encrypt" else decrypt_restore)(args.source,args.destination,key)
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
