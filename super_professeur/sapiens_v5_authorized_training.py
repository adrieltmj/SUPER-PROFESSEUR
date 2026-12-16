"""Authorized V5 CPU training gate, bound to the actual successful diagnostic."""
import argparse
import hashlib
import json
import math
import io
import zipfile
from pathlib import Path
from .sapiens_curriculum import digest
from .sapiens_independent import validate_hash
from .sapiens_v5_audit import audit
from .sapiens_v5_runner import SOURCE_SHA,execute

PREFLIGHT_ARCHIVE_SHA="c15f61510ceebff6b313908bd03a32613be236dacf4ba07fa4aae75effd12975"
PREFLIGHT_REPORT_SHA="28ce12116c45f53889ab0e52b18ed68115f815433f4fcab8347245f72fa969a7"
ADAPTER_SHA="8d9b73e9f3fd8188790726a45bc4b9051a39c283efce90d507a70b376d38158b"
TOKENIZER={"positives":736,"negatives":288,"max_tokens":391}
TRAINING_SHA="fc6bf236d76e703a172fdf494d87f6ec156805ee17cb8ceaed7e260f396e5930"
SUITES={"development":"f7ec7a9b302c795047c8bcd1bddde50c512f7118a3ed927eece46983dd7b8239",
        "final":"3c5c4565417f5c02c146b7568eb4cb5189dd1f835a8bd3d485ca42e0f20188cf"}

def validate_report(r):
    if r.get("source_archive_sha256")!=SOURCE_SHA or r.get("adapter_sha256")!=ADAPTER_SHA or r.get("source_hashes",{}).get("v3_final")!=ADAPTER_SHA:
        raise ValueError("Unapproved source")
    if r.get("tokenizer")!=TOKENIZER or r.get("training_performed") is not False or r.get("restore_verified") is not True:
        raise ValueError("Unapproved diagnostic configuration")
    s=r.get("software",{})
    if s.get("training_sha256")!=TRAINING_SHA or s.get("evaluation_commitments")!=SUITES or s.get("training_examples")!=736 or s.get("exact_prompt_overlap")!=0:
        raise ValueError("Unapproved corpus")
    p=r.get("perturbation_restore",{})
    validate_hash(p.get("perturbed_sha256"))
    if p.get("before_sha256")!=ADAPTER_SHA or p.get("restored_sha256")!=ADAPTER_SHA or p["perturbed_sha256"]==ADAPTER_SHA:raise ValueError("Invalid restoration proof")
    loss=r.get("forward_loss")
    if type(loss) not in (float,int) or not math.isfinite(loss) or loss<0:raise ValueError("Invalid diagnostic loss")
    return r

def load_approved(path):
    if not path.is_file() or path.stat().st_size>100_000:raise ValueError("Invalid diagnostic archive")
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=PREFLIGHT_ARCHIVE_SHA:raise ValueError("Diagnostic archive hash mismatch")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if z.namelist()!=["preflight.json"] or z.getinfo("preflight.json").file_size>200_000:raise ValueError("Invalid diagnostic member")
        report=z.read("preflight.json")
    if hashlib.sha256(report).hexdigest()!=PREFLIGHT_REPORT_SHA:raise ValueError("Diagnostic report hash mismatch")
    return validate_report(json.loads(report))

def verify_runtime(approved,current):
    validate_report(approved);validate_report(current)
    # Compare canonical JSON digests, including integer tier keys after serialization.
    for key in ("software","source_hashes","source_archive_sha256","adapter_sha256","tokenizer"):
        if digest(approved[key])!=digest(current[key]):raise ValueError("Fresh diagnostic differs: "+key)
    return True

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("source-archive","diagnostic-archive","output"):p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--confirm",choices=("TRAIN-V5-ONCE",),required=True)
    p.add_argument("--allow-download",action="store_true")
    a=p.parse_args()
    approved=load_approved(a.diagnostic_archive)
    if digest(approved["software"])!=digest(audit()):raise ValueError("Current corpus audit differs from approved diagnostic")
    execute(a.source_archive,a.output,"train",a.allow_download,approved_preflight=approved)

if __name__=="__main__":main()
