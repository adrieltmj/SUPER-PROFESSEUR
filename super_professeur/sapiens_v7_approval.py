"""V7 single-use execution contract; intentionally disabled."""
import json
import os
from pathlib import Path
from .sapiens_curriculum import digest
from .sapiens_v7_exploration import plan

TRAINING_ENABLED=False
CONFIRMATION="TRAIN-V7-POLICY-ONCE"
BRANCH="refs/heads/training/v7-policy-cpu-authorized"
MESSAGE="Authorize one V7 policy CPU experiment only"
REPO="adrieltmj/SUPER-PROFESSEUR"
WORKFLOW=REPO+"/.github/workflows/sapiens-v7-training.yml@"+BRANCH

def execution_identity():
    expected={"GITHUB_ACTIONS":"true","GITHUB_EVENT_NAME":"push","GITHUB_REF":BRANCH,
              "GITHUB_RUN_ATTEMPT":"1","GITHUB_REPOSITORY":REPO,"GITHUB_WORKFLOW_REF":WORKFLOW}
    if any(os.environ.get(k)!=v for k,v in expected.items()):raise PermissionError("Wrong V7 Actions context")
    sha=os.environ.get("GITHUB_SHA","");run=os.environ.get("GITHUB_RUN_ID","")
    if len(sha)!=40 or any(c not in "0123456789abcdef" for c in sha) or not run.isascii() or not run.isdecimal() or int(run)<=0:
        raise PermissionError("Invalid execution identity")
    path=Path(os.environ.get("GITHUB_EVENT_PATH",""))
    if not path.is_file() or path.stat().st_size>8_000_000:raise PermissionError("Missing push evidence")
    event=json.loads(path.read_text(encoding="utf-8"))
    if event.get("created") is not True or event.get("deleted") is not False or event.get("ref")!=BRANCH or event.get("after")!=sha or event.get("head_commit",{}).get("message")!=MESSAGE:
        raise PermissionError("Only authorized branch creation is permitted")
    return {"run_id":int(run),"commit_sha":sha,"run_attempt":1,"branch":BRANCH,"plan_sha256":digest(plan()),"automatic_promotion":False}

def authorize(confirmation,commitment):
    if TRAINING_ENABLED is not True or confirmation!=CONFIRMATION or commitment!=digest(plan()):
        raise PermissionError("V7 experimental execution locked")
    return execution_identity()
