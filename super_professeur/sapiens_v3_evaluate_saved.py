"""Evaluate a completed V3 snapshot without retraining, on a fresh output path.

Baseline reports are audited but not independently authenticated. An operator
must supply the trusted adapter digest; no automatic promotion is possible.
"""
import argparse
import asyncio
import json
import os
from pathlib import Path

from .sapiens_curriculum_v3 import generate, validate
from .sapiens_training import audit_report, evaluate
from .sapiens_v3_quality import suites, compare
from .sapiens_v3_recovery import verify_snapshot, recover
from .sapiens_v3_worker import atomic_json

MAX_REPORT_BYTES=2*1024**2


def load_baseline(directory, cases):
    result={}
    for name,rows in cases.items():
        path=Path(directory)/("before-"+name+".json")
        if not path.is_file() or path.is_symlink():
            raise ValueError("Missing baseline report: "+name)
        with path.open("rb") as stream:
            raw=stream.read(MAX_REPORT_BYTES+1)
        if len(raw)>MAX_REPORT_BYTES:
            raise ValueError("Baseline report exceeds limit")
        report=json.loads(raw)
        if not audit_report(report,rows) or report["completed"]!=len(rows):
            raise ValueError("Incomplete or invalid baseline: "+name)
        result[name]=report
    return result


def run(session, output, pin, device):
    if device not in ("cpu","cuda:0"):
        raise ValueError("Explicit supported device required")
    session,output=Path(session),Path(output)
    if output.exists() or output.is_symlink():
        raise ValueError("Choose a new evaluation output directory")
    cases=suites()
    baseline=load_baseline(session,cases)
    corpus=validate(generate())["corpus_sha256"]
    snapshot=session/"snapshots"/"final"
    verify_snapshot(snapshot,corpus,pin)
    provider,recovery=recover(snapshot,corpus,pin)
    provider.place_for_evaluation(device)
    output.mkdir(exist_ok=False)
    after={}
    for name,rows in cases.items():
        atomic_json(output/"status.json",{"phase":"evaluation","suite":name})
        after[name]=asyncio.run(evaluate(provider,rows))
        atomic_json(output/("after-"+name+".json"),after[name])
    quality=compare(baseline,after)
    result={"recovery":recovery,"baseline":baseline,"after":after,"quality":quality,
            "training_performed":False,"baseline_provenance_verified":False,
            "independent_qualification":False,"automatic_promotion":False}
    atomic_json(output/"report.json",result)
    atomic_json(output/"status.json",{"phase":"finished",
                "development_gate_passed":quality["development_gate_passed"]})
    return 0 if quality["development_gate_passed"] else 1


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session",required=True,type=Path)
    parser.add_argument("--output",required=True,type=Path)
    parser.add_argument("--adapter-sha256",required=True)
    parser.add_argument("--device",required=True,choices=("cpu","cuda:0"))
    parser.add_argument("--execute",action="store_true")
    args=parser.parse_args()
    if not args.execute:parser.error("Explicit execution authorization required")
    if os.environ.get("HF_HUB_OFFLINE")!="1" or os.environ.get("TRANSFORMERS_OFFLINE")!="1":
        parser.error("Offline execution required; set a separate process and cloud deadline")
    return run(args.session,args.output,args.adapter_sha256,args.device)


if __name__=="__main__":raise SystemExit(main())
