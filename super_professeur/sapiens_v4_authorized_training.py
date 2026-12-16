"""Verify the exact successful V4 preflight before the authorized CPU pilot."""
import argparse
import hashlib
import math
from pathlib import Path
from .sapiens_curriculum import digest
from .sapiens_independent import read
from .sapiens_training import MODEL,REVISION
from .sapiens_v4_audit import audit
from .sapiens_v3_preflight import lineage
from .sapiens_v4_runner import execute

REPORT_SHA256="b28fd3afc1983fdf3e82e6e91c42272eb1f39be433d13e3b2d9207cd440963ce"
ADAPTER_SHA256="8d9b73e9f3fd8188790726a45bc4b9051a39c283efce90d507a70b376d38158b"
BASE_SHA256="76542aea9ec22adddae3ec4b86fcb5450bf0879e2c2dbbe398d4f511bd635daf"

def verify(source,report_path):
    if report_path.stat().st_size>100_000 or hashlib.sha256(report_path.read_bytes()).hexdigest()!=REPORT_SHA256:
        raise ValueError("Wrong authorized preflight report")
    report=read(report_path)
    if report.get("model")!=MODEL or report.get("revision")!=REVISION or report.get("adapter_sha256")!=ADAPTER_SHA256 or report.get("base_sha256")!=BASE_SHA256:
        raise ValueError("Wrong preflight model identity")
    if report.get("forward_pass_verified") is not True or report.get("parameters_unchanged") is not True or report.get("optimizer_steps")!=0 or report.get("training_performed") is not False or not math.isfinite(report["forward_loss"]):
        raise ValueError("Unsuccessful preflight")
    now=audit()
    for key in ("schedule","ordered_rows_sha256","suite_commitments"):
        if report.get(key)!=now[key]:raise ValueError("Preflight corpus drift: "+key)
    if report.get("tokenizer")!={"positive_examples":832,"negative_examples":336,"encoded_examples":1168,"max_encoded_tokens":407}:
        raise ValueError("Unexpected tokenizer evidence")
    initial,arithmetic,previous=(read(source/p) for p in ("initial.json","arithmetic.json","training.json"))
    if lineage(initial,arithmetic,previous)["v3_final"]!=ADAPTER_SHA256 or previous["base_after_sha256"]!=BASE_SHA256:
        raise ValueError("Source adapter differs from preflight")
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--preflight",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--confirm",choices=("TRAIN-V4",),required=True)
    p.add_argument("--allow-download",action="store_true")
    a=p.parse_args()
    verify(a.source,a.preflight)
    execute(a.source,a.output,a.allow_download)

if __name__=="__main__":main()
