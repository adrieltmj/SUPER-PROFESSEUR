"""RC2 dependency inventory and fail-closed advisory scan.

Run in a dedicated environment. Default inventory and pip check are local.
--audit explicitly permits pip-audit to query public advisory services using
installed package names/versions. No installation, upgrade or automatic fix.
This is not a hash-locked build, malware scan or publisher authentication.
"""
import argparse
from importlib import metadata
import hashlib
import json
import re
import subprocess
import sys

def canonical(name):
    return re.sub(r"[-_.]+","-",name).lower()

def inventory():
    packages={}
    duplicates=set()
    for d in metadata.distributions():
        name=d.metadata.get("Name")
        version=d.version
        if not name or not version:
            raise ValueError("Incomplete distribution metadata")
        key=canonical(name)
        if key in packages:
            duplicates.add(key)
        packages[key]=version
    return dict(sorted(packages.items())),sorted(duplicates)

def fingerprint(packages):
    raw=json.dumps(packages,sort_keys=True,separators=(",",":"),ensure_ascii=True)
    return hashlib.sha256(raw.encode("ascii")).hexdigest()

def _run(args,timeout):
    return subprocess.run([sys.executable,"-m",*args],capture_output=True,
                          text=True,encoding="utf-8",errors="replace",
                          timeout=timeout,check=False)

def advisory_result(payload,packages,exit_code):
    if type(payload) is not dict or type(payload.get("dependencies")) is not list:
        raise ValueError("Malformed audit result")
    seen=set()
    findings=[]
    skipped=[]
    for item in payload["dependencies"]:
        if type(item) is not dict or type(item.get("name")) is not str:
            raise ValueError("Malformed audit entry")
        name=canonical(item["name"])
        if name in seen or name not in packages:
            raise ValueError("Audit package mismatch")
        seen.add(name)
        if "skip_reason" in item:
            skipped.append(name)
            continue
        if item.get("version")!=packages[name] or type(item.get("vulns")) is not list:
            raise ValueError("Audit version mismatch")
        for vuln in item["vulns"]:
            if type(vuln) is not dict or type(vuln.get("id")) is not str:
                raise ValueError("Malformed vulnerability entry")
            findings.append({"package":name,"version":packages[name],"id":vuln["id"]})
    missing=sorted(set(packages)-seen)
    if findings:
        status="vulnerabilities_found"
    elif missing or skipped or exit_code!=0:
        status="incomplete"
    else:
        status="no_known_findings"
    return {"status":status,"findings":findings,"skipped":sorted(skipped),"missing":missing}

def report(*,audit=False):
    packages,duplicates=inventory()
    try:
        check=_run(["pip","check"],60)
        consistency="passed" if check.returncode==0 else "failed"
    except (OSError,subprocess.TimeoutExpired):
        consistency="unavailable"
    advisory={"status":"not_requested"}
    if audit:
        try:
            scanned=_run(["pip_audit","--local","--strict","--format=json",
                          "--progress-spinner=off"],300)
            advisory=advisory_result(json.loads(scanned.stdout),packages,scanned.returncode)
        except (ValueError,OSError,subprocess.TimeoutExpired,RecursionError):
            advisory={"status":"unavailable_or_invalid"}
    return {"schema_version":1,"python_version":sys.version.split()[0],
            "packages":packages,"duplicate_distributions":duplicates,
            "inventory_sha256":fingerprint(packages),"pip_check":consistency,
            "advisory":advisory,"artifact_hashes_verified":False,
            "reproducible_install_verified":False,"publication_authorized":False}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit",action="store_true",help="Permit public advisory queries")
    args=parser.parse_args(argv)
    try:
        result=report(audit=args.audit)
    except (ValueError,OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result,indent=2,sort_keys=True))
    ok=result["pip_check"]=="passed" and not result["duplicate_distributions"]
    if args.audit:
        ok=ok and result["advisory"]["status"]=="no_known_findings"
    return 0 if ok else 1

if __name__=="__main__":
    raise SystemExit(main())
