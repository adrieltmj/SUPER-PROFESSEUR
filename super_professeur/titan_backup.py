"""Trusted local operator SQLite backup and non-overwriting restore."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile
import time

MAX_BYTES=256*1024**2
def source(path):
    p=Path(path)
    if p.is_symlink() or not p.is_file() or not 0<p.stat().st_size<=MAX_BYTES:
        raise ValueError("Trusted regular SQLite file required, maximum 256 MiB")
    return p.resolve()

def sha(path):
    h=hashlib.sha256();total=0
    with open(path,"rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            total+=len(chunk)
            if total>MAX_BYTES:raise ValueError("Database exceeds size budget")
            h.update(chunk)
    return h.hexdigest()

def check(db):
    if db.execute("PRAGMA user_version").fetchone()[0]!=1:
        raise ValueError("Unsupported database version")
    if db.execute("PRAGMA quick_check").fetchall()!=[("ok",)] or db.execute("PRAGMA foreign_key_check").fetchone() is not None:
        raise ValueError("Database integrity check failed")
    tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not {"users","sessions","attempts","auth_limits"}<=tables:
        raise ValueError("Missing Foundation tables")

def publish(staged,destination):
    p=Path(destination)
    if not p.parent.is_dir():raise ValueError("Existing private destination directory required")
    if any(os.path.lexists(str(p)+suffix) for suffix in ("","-wal","-shm","-journal")):
        raise FileExistsError("Destination or sidecar already exists")
    created=False
    try:
        fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600);created=True
        with os.fdopen(fd,"wb") as out,open(staged,"rb") as inp:
            for chunk in iter(lambda:inp.read(1024*1024),b""):out.write(chunk)
            out.flush();os.fsync(out.fileno())
        if sha(p)!=sha(staged):raise RuntimeError("Destination hash mismatch")
    except Exception:
        if created:p.unlink(missing_ok=True)
        raise
    return {"path":str(p),"sha256":sha(p),"bytes":p.stat().st_size,"encrypted":False,"destination_overwritten":False}

def backup(database,destination):
    original=source(database)
    with tempfile.TemporaryDirectory(prefix="sp-backup-") as tmp:
        staged=Path(tmp)/"snapshot.sqlite"
        deadline=time.monotonic()+30
        def progress(status,remaining,total):
            if total*page_size>MAX_BYTES or time.monotonic()>deadline:raise ValueError("Snapshot budget exceeded")
        with closing(sqlite3.connect(original.as_uri()+"?mode=ro",uri=True,timeout=5)) as src,closing(sqlite3.connect(staged)) as dst:
            page_size=src.execute("PRAGMA page_size").fetchone()[0]
            src.backup(dst,pages=128,progress=progress,sleep=0.05)
            dst.execute("PRAGMA journal_mode=DELETE")
            check(dst)
        return publish(staged,destination)|{"integrity_checked":True,"consistent_sqlite_snapshot":True}

def restore(snapshot,destination,expected_sha256):
    p=source(snapshot)
    if not isinstance(expected_sha256,str) or not re.fullmatch("[0-9a-f]{64}",expected_sha256):raise ValueError("Expected SHA-256 required")
    if any(os.path.lexists(str(p)+s) for s in ("-wal","-shm","-journal")):raise ValueError("Standalone backup required")
    with tempfile.TemporaryDirectory(prefix="sp-restore-") as tmp:
        staged=Path(tmp)/"restored.sqlite"
        h=hashlib.sha256();total=0
        with p.open("rb") as inp,staged.open("xb") as out:
            for chunk in iter(lambda:inp.read(1024*1024),b""):
                total+=len(chunk)
                if total>MAX_BYTES:raise ValueError("Backup exceeds size budget")
                h.update(chunk);out.write(chunk)
        if h.hexdigest()!=expected_sha256:raise ValueError("Backup hash mismatch")
        with closing(sqlite3.connect(staged)) as db:
            check(db)
            db.execute("DELETE FROM sessions")
            db.execute("DELETE FROM auth_limits")
            db.commit();check(db)
        return publish(staged,destination)|{"integrity_checked":True,"sessions_revoked":True,"active_database_switched":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    b=sub.add_parser("backup");b.add_argument("database");b.add_argument("destination")
    r=sub.add_parser("restore");r.add_argument("snapshot");r.add_argument("destination");r.add_argument("sha256")
    a=p.parse_args()
    result=backup(a.database,a.destination) if a.command=="backup" else restore(a.snapshot,a.destination,a.sha256)
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
