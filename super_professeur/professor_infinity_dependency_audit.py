"""RC2: offline installed-distribution inventory and bounded RECORD checks.

This is not a dependency resolver, vulnerability scanner or signature verifier.
RECORD is local metadata and can itself be tampered with. Only SHA-256 entries
inside the installation root are checked; unrecorded files are not discovered.
"""
import argparse
import base64
import hashlib
import hmac
from importlib import metadata
import json
from pathlib import Path
import platform
import re
import sys

MAX_PACKAGES = 512
MAX_FILES = 4096
MAX_FILE_BYTES = 32 * 1024 * 1024
MAX_TOTAL_BYTES = 128 * 1024 * 1024
DEFAULT_TARGETS = ("fastapi", "uvicorn", "starlette", "pydantic")

def canonical(name):
    if type(name) is not str or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}",name):
        raise ValueError("Invalid distribution name")
    return re.sub(r"[-_.]+","-",name).lower()

def inventory():
    rows = {}
    for d in metadata.distributions():
        if len(rows)>=MAX_PACKAGES:
            raise ValueError("Distribution inventory limit reached")
        name=canonical(d.metadata["Name"])
        version=d.version
        if type(version) is not str or not 1<=len(version)<=128 or any(ord(c)<32 for c in version):
            raise ValueError("Invalid distribution version")
        if name in rows:
            raise ValueError("Duplicate installed distribution: "+name)
        rows[name]={"name":name,"version":version}
    packages=[rows[k] for k in sorted(rows)]
    encoded=json.dumps(packages,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
    return {"packages":packages,"inventory_sha256":hashlib.sha256(encoded).hexdigest(),
            "python_version":platform.python_version(),"system":platform.system(),
            "architecture":platform.machine(),"reproducible_lock":False,
            "vulnerability_scan_performed":False}

def verify_distribution(name):
    name=canonical(name)
    d=metadata.distribution(name)
    root=Path(d.locate_file("")).resolve()
    counts={k:0 for k in ("verified","mismatch","missing","unhashed","unsupported","outside_root","limit","unreadable")}
    checked_bytes=0
    files=d.files
    if files is None:
        return {"name":name,"counts":counts,"checked_bytes":0,
                "status":"no_record","publisher_authenticated":False}
    for i,entry in enumerate(files):
        if i>=MAX_FILES:
            counts["limit"]+=1
            break
        digest=entry.hash
        if digest is None:
            counts["unhashed"]+=1
            continue
        if digest.mode!="sha256":
            counts["unsupported"]+=1
            continue
        try:
            path=Path(d.locate_file(entry)).resolve()
            if not path.is_relative_to(root):
                counts["outside_root"]+=1
                continue
            if not path.exists():
                counts["missing"]+=1
                continue
            if not path.is_file():
                counts["unreadable"]+=1
                continue
            remaining=min(MAX_FILE_BYTES,MAX_TOTAL_BYTES-checked_bytes)
            if remaining<=0 or path.stat().st_size>remaining:
                counts["limit"]+=1
                continue
            with path.open("rb") as stream:
                raw=stream.read(remaining+1)
            if len(raw)>remaining:
                counts["limit"]+=1
                checked_bytes+=remaining
                continue
            checked_bytes+=len(raw)
            actual=base64.urlsafe_b64encode(hashlib.sha256(raw).digest()).decode("ascii").rstrip("=")
            counts["verified" if hmac.compare_digest(actual,digest.value) else "mismatch"]+=1
        except (OSError,RuntimeError,ValueError,TypeError):
            counts["unreadable"]+=1
    bad=counts["mismatch"]+counts["missing"]+counts["unreadable"]
    incomplete=sum(counts[k] for k in ("unhashed","unsupported","outside_root","limit"))
    status="failed" if bad else "partial" if incomplete or not counts["verified"] else "matched_record"
    return {"name":name,"counts":counts,"checked_bytes":checked_bytes,
            "status":status,"publisher_authenticated":False}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",nargs="*",default=None,metavar="PACKAGE",
                        help="Check named distributions; no names selects core runtime")
    args=parser.parse_args(argv)
    try:
        result=inventory()
        if args.verify is not None:
            names=args.verify or DEFAULT_TARGETS
            if len(names)>16 or len(set(map(canonical,names)))!=len(names):
                raise ValueError("Invalid verification targets")
            result["record_checks"]=[]
            for name in names:
                try:
                    row=verify_distribution(name)
                except metadata.PackageNotFoundError:
                    row={"name":canonical(name),"status":"not_installed"}
                result["record_checks"].append(row)
    except (ValueError,OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result,sort_keys=True,indent=2))
    # Partial coverage is deliberately nonzero. No exit code implies publisher trust.
    return int(any(r["status"]!="matched_record" for r in result.get("record_checks",[])))

if __name__=="__main__":
    raise SystemExit(main())
