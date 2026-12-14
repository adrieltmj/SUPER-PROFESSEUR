from types import SimpleNamespace
import pytest
from super_professeur import professor_infinity_neural_preflight as n

def test_default_never_loads_or_probes(monkeypatch):
    monkeypatch.setattr(n,"installed",lambda:{k:None for k in n.DEPENDENCIES})
    monkeypatch.setattr(n,"inspect_gpu",lambda:pytest.fail("Unexpected GPU probe"))
    monkeypatch.setattr(n,"adapter_manifest",lambda *a:pytest.fail("Unexpected adapter check"))
    r=n.report()
    assert r["missing_dependencies"]==list(n.DEPENDENCIES)
    assert not r["preflight_eligible"]
    assert r["gpu"]["status"]=="not_requested"

def test_eligible_does_not_certify(monkeypatch):
    monkeypatch.setattr(n,"installed",lambda:{k:"fixture" for k in n.DEPENDENCIES})
    calls=[]
    monkeypatch.setattr(n,"adapter_manifest",lambda p,h:calls.append((p,h)))
    monkeypatch.setattr(n,"inspect_gpu",lambda:{"status":"eligible_hint"})
    r=n.report(adapter="fixture",gpu_probe=True)
    assert calls==[("fixture",n.MANIFEST_SHA)]
    assert r["preflight_eligible"] and not r["blockers"]
    for k in ("neural_certified","parameter_identity_verified","base_cache_verified",
              "inference_performed","training_performed","automatic_promotion","independent_exam_performed"):
        assert r[k] is False

def test_manifest_failure_is_blocker(monkeypatch):
    monkeypatch.setattr(n,"installed",lambda:{k:"fixture" for k in n.DEPENDENCIES})
    def fail(*args):
        raise ValueError("private path")
    monkeypatch.setattr(n,"adapter_manifest",fail)
    r=n.report(adapter="fixture")
    assert r["adapter_status"]=="rejected"
    assert "private path" not in str(r)

def test_gpu_failure_is_blocker(monkeypatch):
    monkeypatch.setattr(n,"installed",lambda:{k:"fixture" for k in n.DEPENDENCIES})
    def fail():
        raise RuntimeError("private hardware details")
    monkeypatch.setattr(n,"inspect_gpu",fail)
    r=n.report(gpu_probe=True)
    assert r["gpu"]=={"status":"unavailable"}
    assert not r["preflight_eligible"]

def test_cli_returns_nonzero(monkeypatch,capsys):
    monkeypatch.setattr(n,"installed",lambda:{k:None for k in n.DEPENDENCIES})
    assert n.main([])==1
    assert '"neural_certified": false' in capsys.readouterr().out

def test_metadata_missing(monkeypatch):
    def version(name):
        if name=="torch":
            raise n.metadata.PackageNotFoundError(name)
        return "fixture"
    monkeypatch.setattr(n.metadata,"version",version)
    assert n.installed()["torch"] is None
    assert n.installed()["peft"]=="fixture"

def test_bad_flag():
    with pytest.raises(ValueError):
        n.report(gpu_probe=1)
