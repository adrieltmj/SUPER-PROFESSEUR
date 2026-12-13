"""SUPREME III: dimension-constrained multivariate regression.

Shares the exact SI conversion, coefficient validation and report machinery
with GENESIS II and the bounded training-only beam search with GENESIS III.
"""
import argparse
import json
from pathlib import Path
from .genesis_dimensions import _discover
from .genesis_certificates import checksum,unique_object,reject_constant

def discover(request):
    return _discover(request,multivariate=True)

def reproduce(report):
    if not isinstance(report,dict) or not {"request","sha256"}<=report.keys():
        raise ValueError("Invalid report")
    if checksum({k:v for k,v in report.items() if k!="sha256"})!=report["sha256"]:
        raise ValueError("Report checksum mismatch")
    result=discover(report["request"])
    return {"matches":result==report,"sha256":result["sha256"],"independent_verification":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("request",type=Path);p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    if args.request.stat().st_size>65536:p.error("Input exceeds 64 KiB")
    request=json.loads(args.request.read_text(encoding="utf-8"),object_pairs_hook=unique_object,parse_constant=reject_constant)
    report=discover(request)
    with args.output.open("x",encoding="utf-8") as f:
        json.dump(report,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(json.dumps({k:report[k] for k in ("status","search","selected_model","sha256")},indent=2))
    return 0

if __name__=="__main__":raise SystemExit(main())
