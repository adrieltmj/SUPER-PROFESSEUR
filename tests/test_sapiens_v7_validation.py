import json
import hashlib
import struct
import pytest
from super_professeur.sapiens_curriculum import digest
from super_professeur.sapiens_v7_exploration import plan,ExplorationGate
from super_professeur.sapiens_v7_runner import replay
from super_professeur.sapiens_v7_approval import authorize,execution_identity,BRANCH,MESSAGE,WORKFLOW,REPO,CONFIRMATION
from super_professeur.sapiens_v6_error_audit import tensor_fingerprints
from super_professeur.sapiens_v6_objective import scalar_objective

def test_activation_context(monkeypatch,tmp_path):
    import super_professeur.sapiens_v7_approval as a
    sha="a"*40;event=tmp_path/"event.json"
    event.write_text(json.dumps({"created":True,"deleted":False,"ref":BRANCH,"after":sha,"head_commit":{"message":MESSAGE}}))
    for k,v in {"GITHUB_ACTIONS":"true","GITHUB_EVENT_NAME":"push","GITHUB_REF":BRANCH,"GITHUB_RUN_ATTEMPT":"1",
                "GITHUB_REPOSITORY":REPO,"GITHUB_WORKFLOW_REF":WORKFLOW,"GITHUB_SHA":sha,"GITHUB_RUN_ID":"123","GITHUB_EVENT_PATH":str(event)}.items():monkeypatch.setenv(k,v)
    with pytest.raises(PermissionError):authorize(CONFIRMATION,digest(plan()))
    monkeypatch.setattr(a,"TRAINING_ENABLED",True)
    assert authorize(CONFIRMATION,digest(plan()))["run_id"]==123
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT","2")
    with pytest.raises(PermissionError):authorize(CONFIRMATION,digest(plan()))
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT","1")
    event.write_text(json.dumps({"created":False,"deleted":False,"ref":BRANCH,"after":sha,"head_commit":{"message":MESSAGE}}))
    with pytest.raises(PermissionError):authorize(CONFIRMATION,digest(plan()))

def blob(v):
    h=json.dumps({"x":{"dtype":"F32","shape":[1],"data_offsets":[0,4]}}).encode()
    data=struct.pack("<f",v)
    return struct.pack("<Q",len(h))+h+data,hashlib.sha256(b"x\0(1,)\0"+data).hexdigest()

@pytest.mark.parametrize("policy",["reset_on_plateau","accumulate_on_plateau"])
def test_full_replay_no_training(tmp_path,monkeypatch,policy):
    import super_professeur.sapiens_v7_runner as runner
    raw,initial=blob(1.);ref=tensor_fingerprints(raw);base="f"*64
    p=plan();p["initial_adapter_sha256"]=initial
    monkeypatch.setattr(runner,"plan",lambda:p)
    gate=ExplorationGate(policy,initial,base);active=initial;generation=0;counter=0;steps=[];checks=[]
    def observations(rows,adapter):
        return {"suite_sha256":digest(rows),"adapter_sha256":adapter,
                "records":[{"id":r["id"],"completed":True,"output":"INVALID"} for r in rows]}
    for step in (0,8,16,24):
        if step:
            for e in p["entries"][step-8:step]:
                _,after=blob(e["step"]+2.);counter+=1
                nll=[1.]*4;loss=scalar_objective(e["batch"],"supervised",nll,[])["total"]
                rec={"optimization":{"step":e["step"],"batch_sha256":digest(e["batch"]),"rate":e["rate"],"positive_nll":nll,"penalties":[],"loss":loss,"gradient_norm_before":2.,"gradient_norm_after":1.},
                     "telemetry":{"parameter_norm_before":1.,"parameter_delta_norm":.1,"gradient_norm_before":2.,"gradient_norm_after":1.},
                     "relative_update_norm":.1,"before_sha256":active,"after_sha256":after,"optimizer_generation":generation,"optimizer_step":counter}
                active=after;steps.append(rec)
        data,h=blob(step+2.) if step else blob(1.)
        assert h==active
        (tmp_path/f"checkpoint-{step:03d}.safetensors").write_bytes(data)
        d=observations(gate.dev,active);m=observations(gate.methods,active)
        event=gate.observe(step,active,base,d,m)
        if step==0:prior={"base_sha256":base,"baseline_observations_sha256":digest([d,m])}
        if event["restore_required"]:
            active=initial;generation+=1;counter=0;gate.acknowledge_restore(initial,base,True)
        checks.append({"step":step,"development":d,"methods":m,"decision":gate.history[-1],"post_checkpoint_sha256":active,
                       "optimizer_generation":generation,"optimizer_step":counter})
    result=gate.finish(active,base)
    (tmp_path/"adapter.safetensors").write_bytes(raw)
    report={"policy":policy,"plan_sha256":digest(p),"steps":steps,"checkpoints":checks,"result":result,"final_adapter_sha256":active,"base_sha256":base}
    assert replay(tmp_path,report,prior,ref)["updates"]==24
    assert generation==(3 if policy=="reset_on_plateau" else 1)
    (tmp_path/"checkpoint-016.safetensors").write_bytes(blob(999.)[0])
    with pytest.raises(ValueError):replay(tmp_path,report,prior,ref)
