import subprocess
from types import SimpleNamespace

import pytest

from super_professeur import sapiens_v3_gpu_smoke as smoke


def evidence():
    return {"device":"cuda:0","optimizer_steps":4,"examples_processed":16,
            "history":[{"loss":1.,"sft":0.9,"contrast":0.4} for _ in range(4)],
            "base_unchanged":True,"base_before_sha256":"a"*64,"base_after_sha256":"a"*64,
            "weights_changed":True,"adapter_before_sha256":"b"*64,"adapter_after_sha256":"c"*64}


def test_smoke_success_is_not_qualification():
    result=smoke.assess(evidence(),{"total":4,"completed":4},1000,2000)
    assert result["smoke_passed"]
    assert not result["full_training_performed"]
    assert not result["independent_qualification"]
    assert not result["automatic_promotion"]


@pytest.mark.parametrize("key,value",[("device","cpu"),("optimizer_steps",3),
    ("base_after_sha256","d"*64),("weights_changed",False),("history",[{"loss":float("nan")}])])
def test_reject_invalid_training_evidence(key,value):
    training=evidence()
    training[key]=value
    assert not smoke.assess(training,{"total":4,"completed":4},1000,2000)["smoke_passed"]


def test_inference_and_memory_required():
    assert not smoke.assess(evidence(),{"total":4,"completed":3},1000,2000)["smoke_passed"]
    assert not smoke.assess(evidence(),{"total":4,"completed":4},0,2000)["smoke_passed"]


def test_no_launch_without_preflight(tmp_path,monkeypatch):
    monkeypatch.setattr(smoke,"preflight",lambda p:{"ready":False})
    def forbidden(*a,**kw):pytest.fail("Unexpected launch")
    monkeypatch.setattr(smoke.subprocess,"run",forbidden)
    assert smoke.run(tmp_path/"gpu")["status"]=="blocked"


def test_bounded_offline_command(tmp_path,monkeypatch):
    monkeypatch.setattr(smoke,"preflight",lambda p:{"ready":True})
    def fake(command,**kw):
        assert "--worker" in command
        assert kw["timeout"]==300
        assert kw["env"]["HF_HUB_OFFLINE"]=="1"
        assert kw["env"]["TRANSFORMERS_OFFLINE"]=="1"
        return SimpleNamespace(returncode=0)
    monkeypatch.setattr(smoke.subprocess,"run",fake)
    result=smoke.run(tmp_path/"gpu")
    assert result["status"]=="completed"
    assert not result["cloud_stop_guaranteed"]


def test_timeout_is_not_success(tmp_path,monkeypatch):
    monkeypatch.setattr(smoke,"preflight",lambda p:{"ready":True})
    def fake(command,**kw):raise subprocess.TimeoutExpired(command,kw["timeout"])
    monkeypatch.setattr(smoke.subprocess,"run",fake)
    assert smoke.run(tmp_path/"gpu")["status"]=="timeout"
