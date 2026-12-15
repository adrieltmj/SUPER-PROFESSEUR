import subprocess
import sys
from types import SimpleNamespace

import pytest

from super_professeur import sapiens_v2_local_runner as runner


def test_missing_dependencies_blocks(tmp_path, monkeypatch):
    monkeypatch.setattr(runner.importlib.util, "find_spec", lambda name: None)
    monkeypatch.setattr(runner.subprocess, "run",
                        lambda *a, **k: pytest.fail("Must not start"))
    result = runner.run(tmp_path/"new", 5)
    assert result["status"] == "blocked"
    assert not result["preflight"]["ready"]
    assert not result["qualification_confirmed"]


def test_missing_checkpoint_blocks(tmp_path, monkeypatch):
    monkeypatch.setattr(runner.importlib.util, "find_spec", lambda name: object())
    fake = SimpleNamespace(snapshot_download=lambda *a, **k: str(tmp_path/"missing"))
    monkeypatch.setitem(sys.modules, "huggingface_hub", fake)
    assert not runner.preflight(tmp_path/"new")["ready"]


def test_cache_preflight(tmp_path, monkeypatch):
    snapshot = tmp_path/"snapshot"
    snapshot.mkdir()
    for name in ("config.json", "tokenizer_config.json", "tokenizer.json", "model.safetensors"):
        (snapshot/name).touch()
    def cached(model, **kwargs):
        assert model == runner.MODEL
        assert kwargs == {"revision":runner.REVISION,"local_files_only":True}
        return str(snapshot)
    monkeypatch.setitem(sys.modules, "huggingface_hub", SimpleNamespace(snapshot_download=cached))
    monkeypatch.setattr(runner.importlib.util, "find_spec", lambda name: object())
    monkeypatch.setattr(runner.shutil, "disk_usage", lambda path: SimpleNamespace(free=runner.MIN_DISK))
    assert runner.preflight(tmp_path/"new")["ready"]
    assert not runner.preflight(snapshot)["ready"]
    (snapshot/"tokenizer.json").unlink()
    assert not runner.preflight(tmp_path/"new")["ready"]


@pytest.mark.parametrize("minutes", [0, 31, True, 1.5])
def test_deadline_bounds(tmp_path, minutes):
    with pytest.raises(ValueError):
        runner.run(tmp_path/"new", minutes)


@pytest.mark.parametrize("code,status", [(0,"completed"), (1,"failed")])
def test_child_execution(tmp_path, monkeypatch, code, status):
    monkeypatch.setattr(runner, "preflight", lambda p: {"ready":True})
    def child(args, **kwargs):
        assert "--allow-download" not in args
        assert "--execute" in args
        assert kwargs["timeout"] == 300
        assert kwargs["env"]["HF_HUB_OFFLINE"] == "1"
        assert kwargs["env"]["TRANSFORMERS_OFFLINE"] == "1"
        return SimpleNamespace(returncode=code)
    monkeypatch.setattr(runner.subprocess, "run", child)
    result = runner.run(tmp_path/"new", 5)
    assert result["status"] == status
    assert not result["automatic_promotion"]


@pytest.mark.parametrize("error,status", [
    (subprocess.TimeoutExpired("python", 60), "timeout"),
    (OSError("cannot spawn"), "launch_error"),
])
def test_failure_is_reported(tmp_path, monkeypatch, error, status):
    monkeypatch.setattr(runner, "preflight", lambda p: {"ready":True})
    def fail(*args, **kwargs):
        raise error
    monkeypatch.setattr(runner.subprocess, "run", fail)
    result = runner.run(tmp_path/"new", 1)
    assert result["status"] == status
    assert not result["qualification_confirmed"]
