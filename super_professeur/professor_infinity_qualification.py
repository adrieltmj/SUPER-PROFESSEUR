"""T. INFINITY 200: fail-closed release evidence checklist.

This checks the completeness and consistency of operator-reported evidence.
It neither authenticates reports nor grants publication permission.
No network, release, installation, model access or automatic approval.
"""
import argparse
import json
from pathlib import Path
import re

MAX_REPORT_BYTES = 131072
REQUIRED = {
    "cpu_ci": "Full CPU regression suite for exact release commit",
    "browser_ci": "Browser and touch interaction regression suite",
    "security": "Independent security and dependency audit",
    "hardware": "Hardware probe and actual resource enforcement",
    "distributed": "Authenticated real worker, budget and failure tests",
    "offline": "Disconnected local workflow and backup restoration",
    "energy": "Measured energy and animation performance",
    "size": "Measured final installer size and dependencies",
    "load": "HTTP load, prolonged stability, RSS and benchmark thresholds",
    "android": "Physical Android device and native package validation",
    "windows": "Native Windows installation and runtime tests",
    "linux": "Native Linux installation and runtime tests",
    "macos": "Native macOS installation and runtime tests",
    "updates": "Signed update, installation, recovery and rollback tests",
    "data_protection": "Data and model preservation and restore tests",
    "roadmap": "Traceable acceptance evidence for all 200 requested chantiers",
    "release": "Final package reproducibility and operator review",
}

def _hex(value, size):
    return type(value) is str and re.fullmatch("[0-9a-f]{"+str(size)+"}",value) is not None

def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate evidence field")
        result[key] = value
    return result

def evaluate(document, expected_commit):
    if not _hex(expected_commit,40):
        raise ValueError("Expected full commit SHA required")
    if type(document) is not dict or set(document) != {"schema_version","commit","checks"}:
        raise ValueError("Invalid evidence envelope")
    if type(document["schema_version"]) is not int or document["schema_version"] != 1:
        raise ValueError("Unsupported evidence version")
    if document["commit"] != expected_commit:
        raise ValueError("Evidence belongs to another commit")
    checks = document["checks"]
    if type(checks) is not dict or not set(checks) <= set(REQUIRED):
        raise ValueError("Invalid check identifiers")
    blocked = {}
    reported_passes = 0
    for name in REQUIRED:
        item = checks.get(name)
        if name not in checks:
            blocked[name] = "missing"
            continue
        if type(item) is not dict or set(item) != {"status","commit","artifact_sha256"}:
            raise ValueError("Invalid check record: "+name)
        if item["commit"] != expected_commit:
            raise ValueError("Stale evidence: "+name)
        if type(item["status"]) is not str or item["status"] not in {"pass","fail","pending"}:
            raise ValueError("Invalid check status: "+name)
        digest = item["artifact_sha256"]
        if item["status"] == "pending":
            if digest is not None and not _hex(digest,64):
                raise ValueError("Invalid artifact digest: "+name)
            blocked[name] = "pending"
        else:
            if not _hex(digest,64):
                raise ValueError("Artifact SHA-256 required: "+name)
            if item["status"] == "pass":
                reported_passes += 1
            else:
                blocked[name] = "failed"
    return {"commit":expected_commit,"required_checks":len(REQUIRED),
            "reported_passes":reported_passes,"blockers":blocked,
            "reported_evidence_complete":not blocked,
            "evidence_authentication_performed":False,
            "publication_authorized":False,
            "status":"manual_review_required" if not blocked else "blocked"}

def load_report(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(MAX_REPORT_BYTES+1)
    if len(raw)>MAX_REPORT_BYTES:
        raise ValueError("Evidence file size limit")
    try:
        return json.loads(raw.decode("utf-8"),object_pairs_hook=_unique)
    except (ValueError,UnicodeError,RecursionError) as exc:
        raise ValueError("Invalid evidence JSON") from exc

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit",required=True)
    parser.add_argument("--report")
    args=parser.parse_args(argv)
    try:
        document=load_report(args.report) if args.report else {
            "schema_version":1,"commit":args.commit,"checks":{}}
        result=evaluate(document,args.commit)
    except (ValueError,OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result,indent=2,sort_keys=True))
    # Exit 0 means checklist completeness only, not permission to publish.
    return 0 if result["reported_evidence_complete"] else 1

if __name__=="__main__":
    raise SystemExit(main())
