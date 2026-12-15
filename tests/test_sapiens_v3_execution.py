import json
import subprocess
from types import SimpleNamespace

import pytest

from super_professeur import sapiens_v3_local_runner as runner
from super_professeur.sapiens_v3_worker import atomic_json, save_snapshot


def test_atomic_json_and_status_replacement(tmp_path):
    target=tmp_path/"status.json"
    atomic_json(target,{"phase":"training"})
    atomic_json(target,{"phase":"training_saved"})
    assert json.loads(target.read_text())=={"phase":"training_saved"}
    assert not (tmp_path/"status.json.tmp").exists()


def test_preflight_blocks_launch(tmp_path,monkeypatch):
    monkeypatch.setattr(runner,"preflight",lambda p:{"ready":False})
    def forbidden(*args,**kwargs):
        pytest.fail("Blocked preflight must not execute a process")
    monkeypatch.setattr(runner.subprocess,"run",forbidden)
    assert runner.run(tmp_path/"new",5,"cuda:0")["status"]=="blocked"


@pytest.mark.parametrize("minutes",[0,31,True,2.5])
def test_deadline_validation(tmp_path,minutes):
    with pytest.raises(ValueError):
        runner.run(tmp_path/"new",minutes,"cpu")


def test_explicit_device(tmp_path):
    with pytest.raises(ValueError):
        runner.run(tmp_path/"new",5,"auto")


def test_launch_offline_and_bounded(tmp_path,monkeypatch):
    monkeypatch.setattr(runner,"preflight",lambda p:{"ready":True})
    def launch(command,**kwargs):
        assert command[-2:]==["--device","cuda:0"]
        assert kwargs["timeout"]==300
        assert kwargs["env"]["HF_HUB_OFFLINE"]=="1"
        assert kwargs["env"]["TRANSFORMERS_OFFLINE"]=="1"
        return SimpleNamespace(returncode=1)
    monkeypatch.setattr(runner.subprocess,"run",launch)
    result=runner.run(tmp_path/"new",5,"cuda:0")
    assert result["status"]=="failed"
    assert not result["cloud_stop_guaranteed"]
    assert not result["automatic_promotion"]


def test_timeout_not_success(tmp_path,monkeypatch):
    monkeypatch.setattr(runner,"preflight",lambda p:{"ready":True})
    def timed_out(*args,**kwargs):
        raise subprocess.TimeoutExpired(args[0],kwargs["timeout"])
    monkeypatch.setattr(runner.subprocess,"run",timed_out)
    assert runner.run(tmp_path/"new",1,"cpu")["status"]=="timeout"


def test_snapshot_integrity_and_overwrite_guard(tmp_path):
    torch=pytest.importorskip("torch")
    pytest.importorskip("safetensors")
    import hashlib
    adapters={"layer.a":torch.tensor([1.,2.])}
    manifest=save_snapshot(tmp_path,adapters,16,"a"*64)
    folder=tmp_path/"step-0016"
    assert manifest["adapter_sha256"]==hashlib.sha256((folder/"adapter.safetensors").read_bytes()).hexdigest()
    assert json.loads((folder/"manifest.json").read_text())==manifest
    assert not manifest["resumable_training"]
    assert not (tmp_path/"step-0016.partial").exists()
    with pytest.raises(ValueError):
        save_snapshot(tmp_path,adapters,16,"a"*64)
