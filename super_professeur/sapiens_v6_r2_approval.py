"""R2 execution revision: reuse the exact R1 scientific plan and evidence."""
import json
import os
from pathlib import Path
from .sapiens_v6_r1_approval import PLAN_SHA,REPORT_SHA

TRAINING_ENABLED=False
CONFIRMATION="TRAIN-V6-R2-ONCE"
BRANCH="refs/heads/training/v6-r2-cpu-authorized"
MESSAGE="Authorize one V6-R2 CPU training only"
WORKFLOW="adrieltmj/SUPER-PROFESSEUR/.github/workflows/sapiens-v6-r2-training.yml@"+BRANCH
PREVIOUS_RUN=49752356708

def execution_identity():
    """Check the actual Actions event, first attempt and creation-only branch."""
    expected={"GITHUB_ACTIONS":"true","GITHUB_EVENT_NAME":"push","GITHUB_REF":BRANCH,
              "GITHUB_RUN_ATTEMPT":"1","GITHUB_REPOSITORY":"adrieltmj/SUPER-PROFESSEUR",
              "GITHUB_WORKFLOW_REF":WORKFLOW}
    if any(os.environ.get(k)!=v for k,v in expected.items()):
        raise ValueError("R2 training locked outside the authorized Actions context")
    sha=os.environ.get("GITHUB_SHA","")
    run=os.environ.get("GITHUB_RUN_ID","")
    if len(sha)!=40 or any(c not in "0123456789abcdef" for c in sha) or not run.isascii() or not run.isdecimal() or int(run)<=0 or int(run)==PREVIOUS_RUN:
        raise ValueError("Invalid R2 execution identity")
    path=Path(os.environ.get("GITHUB_EVENT_PATH",""))
    if not path.is_file() or path.stat().st_size>8_000_000:raise ValueError("Missing R2 push evidence")
    event=json.loads(path.read_text(encoding="utf-8"))
    if event.get("created") is not True or event.get("deleted") is not False or event.get("ref")!=BRANCH or event.get("after")!=sha or event.get("head_commit",{}).get("message")!=MESSAGE:
        raise ValueError("R2 requires first creation of its authorized branch")
    return {"revision":"v6-r2","run_id":int(run),"commit_sha":sha,"run_attempt":1,
            "branch":BRANCH,"previous_run_id":PREVIOUS_RUN,"experiment_sha256":PLAN_SHA,
            "preflight_sha256":REPORT_SHA,"automatic_promotion":False}

def authorize_r2(confirmation,commitment):
    if TRAINING_ENABLED is not True or confirmation!=CONFIRMATION:
        raise ValueError("R2 training locked; separate activation required")
    if commitment!=PLAN_SHA:raise ValueError("Unapproved R2 plan")
    execution_identity()
