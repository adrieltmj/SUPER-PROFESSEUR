import pytest
from super_professeur.sapiens_registry import Registry
from super_professeur.sapiens_gpu_training import configuration,file_hash
from super_professeur.sapiens_preflight import estimate

def test_estimate():
    a=estimate(configuration("qwen-math-1.5b","lora",2,1))
    b=estimate(configuration("qwen-math-1.5b","qlora",2,1))
    assert a["base_weight_bytes_ideal"]==4*b["base_weight_bytes_ideal"]
    assert a["max_optimizer_steps"]==768
    assert not a["peak_vram_estimated"]

def test_registry(tmp_path,monkeypatch):
    from super_professeur import sapiens_registry as mod
    source=tmp_path/"source"
    source.mkdir()
    (source/"adapter_config.json").write_text("{}")
    (source/"adapter_model.safetensors").write_bytes(b"one")
    def inspect(_):
        return {"checkpoint":{"files":{n:file_hash(source/n) for n in ("adapter_config.json","adapter_model.safetensors")}},"status":"experimental_pass","deployment_allowed":False},source
    monkeypatch.setattr(mod,"inspect_run",inspect)
    r=Registry(tmp_path/"registry")
    first=r.register(source)
    assert r.register(source)==first
    assert not r.select(first)["deployment_allowed"]
    with pytest.raises(ValueError):
        r.rollback()
    (source/"adapter_model.safetensors").write_bytes(b"two")
    second=r.register(source)
    r.select(second)
    assert r.rollback()["id"]==first
    assert r.list()["selected"]==first
    (r.artifacts/first/"adapter_model.safetensors").write_bytes(b"tampered")
    with pytest.raises(RuntimeError):
        r.select(first)

def test_failed_candidate(tmp_path,monkeypatch):
    from super_professeur import sapiens_registry as mod
    for n in ("adapter_config.json","adapter_model.safetensors"):
        (tmp_path/n).write_bytes(b"x")
    data={"status":"experimental_failed","checkpoint":{"files":{n:file_hash(tmp_path/n) for n in ("adapter_config.json","adapter_model.safetensors")}}}
    monkeypatch.setattr(mod,"inspect_run",lambda _: (data,tmp_path))
    r=Registry(tmp_path/"registry")
    ident=r.register(tmp_path)
    with pytest.raises(ValueError):
        r.select(ident)
