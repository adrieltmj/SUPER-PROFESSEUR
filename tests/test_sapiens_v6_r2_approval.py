"""R2 gate tests are synthetic: never create an optimizer."""
import json
import pytest
from pathlib import Path
from super_professeur import sapiens_v6_r2_approval as r2
from super_professeur.sapiens_v6_runner import authorize,execute
from super_professeur.sapiens_v6_r1_approval import PLAN_SHA

@pytest.fixture
def event_context(monkeypatch,tmp_path):
    sha="a"*40
    path=tmp_path/"event.json"
    event={"created":True,"deleted":False,"ref":r2.BRANCH,"after":sha,"head_commit":{"message":r2.MESSAGE}}
    path.write_text(json.dumps(event))
    env={"GITHUB_ACTIONS":"true","GITHUB_EVENT_NAME":"push","GITHUB_REF":r2.BRANCH,
         "GITHUB_RUN_ATTEMPT":"1","GITHUB_REPOSITORY":"adrieltmj/SUPER-PROFESSEUR",
         "GITHUB_WORKFLOW_REF":r2.WORKFLOW,"GITHUB_SHA":sha,"GITHUB_RUN_ID":"49799999999","GITHUB_EVENT_PATH":str(path)}
    for k,v in env.items():monkeypatch.setenv(k,v)
    return path,event

def test_default_lock_and_no_output(monkeypatch,tmp_path,event_context):
    monkeypatch.setattr(r2,"TRAINING_ENABLED",False)
    out=tmp_path/"never-created"
    for confirmation in (r2.CONFIRMATION,"TRAIN-V6-R1-ONCE",None):
        with pytest.raises(ValueError,match="locked"):
            execute("train",confirmation,PLAN_SHA,tmp_path/"v3",tmp_path/"v5",out,protocol="reinforced")
    assert not out.exists()

def test_valid_simulated_context_and_old_token_rejected(monkeypatch,event_context):
    monkeypatch.setattr(r2,"TRAINING_ENABLED",True)
    authorize("train",r2.CONFIRMATION,PLAN_SHA,"reinforced")
    assert r2.execution_identity()["revision"]=="v6-r2"
    with pytest.raises(ValueError):authorize("train","TRAIN-V6-R1-ONCE",PLAN_SHA,"reinforced")
    with pytest.raises(ValueError):authorize("train",r2.CONFIRMATION,"f"*64,"reinforced")

@pytest.mark.parametrize("key,value",[
    ("GITHUB_RUN_ATTEMPT","2"),("GITHUB_REF","refs/heads/main"),
    ("GITHUB_EVENT_NAME","workflow_dispatch"),("GITHUB_WORKFLOW_REF","other"),
    ("GITHUB_RUN_ID",str(r2.PREVIOUS_RUN)),("GITHUB_ACTIONS","false"),
    ("GITHUB_SHA","b"*40),
])
def test_wrong_context_refused(monkeypatch,event_context,key,value):
    monkeypatch.setattr(r2,"TRAINING_ENABLED",True)
    monkeypatch.setenv(key,value)
    with pytest.raises(ValueError):authorize("train",r2.CONFIRMATION,PLAN_SHA,"reinforced")

@pytest.mark.parametrize("patch",[
    {"created":False},{"deleted":True},{"head_commit":{"message":"other"}},
])
def test_wrong_event_refused(monkeypatch,event_context,patch):
    monkeypatch.setattr(r2,"TRAINING_ENABLED",True)
    path,event=event_context;path.write_text(json.dumps({**event,**patch}))
    with pytest.raises(ValueError):authorize("train",r2.CONFIRMATION,PLAN_SHA,"reinforced")

def test_workflows_are_separated():
    folder=Path(__file__).resolve().parents[1]/".github/workflows"
    old=(folder/"sapiens-v6-r1-training.yml").read_text()
    new=(folder/"sapiens-v6-r2-training.yml").read_text()
    assert "if: false &&" in old
    assert "github.event.created == true" in new and "github.run_attempt == 1" in new
    assert "timeout-minutes: 30" in new and "TRAIN-V6-R2-ONCE" in new
    assert "workflow_dispatch:" not in new and "schedule:" not in new
    assert "49752356708" in new and "verify_historical_audit" in new
