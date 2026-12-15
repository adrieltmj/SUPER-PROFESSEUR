"""Authenticate standalone local backup bytes with an operator-held secret."""
import hashlib
import hmac
import os
from pathlib import Path
import re
from .titan_backup import source,sha,restore
from .science import canonical

def mac(data,key):
    if not isinstance(key,bytes) or len(key)<32:raise ValueError("At least 32 secret bytes required")
    return hmac.new(key,canonical(data).encode("utf-8"),hashlib.sha256).hexdigest()

def manifest(snapshot,key):
    p=source(snapshot)
    if any(os.path.lexists(str(p)+s) for s in ("-wal","-shm","-journal")):raise ValueError("Standalone snapshot required")
    data={"version":"omega-backup-v1","sha256":sha(p),"bytes":p.stat().st_size,"encrypted":False}
    return data|{"hmac_sha256":mac(data,key)}

def restore_authenticated(snapshot,destination,report,key):
    if not isinstance(report,dict) or set(report)!={"version","sha256","bytes","encrypted","hmac_sha256"} or not isinstance(report["hmac_sha256"],str):
        raise ValueError("Invalid manifest")
    expected=manifest(snapshot,key)
    if not hmac.compare_digest(expected["hmac_sha256"],report["hmac_sha256"]) or report!=expected:
        raise ValueError("Backup authentication failed")
    # Existing restore verifies the copied bytes again before modifying the new DB.
    return restore(snapshot,destination,report["sha256"])|{"manifest_authenticated":True,"encryption_provided":False}
