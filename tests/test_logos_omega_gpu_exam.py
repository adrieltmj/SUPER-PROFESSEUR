import hashlib
import json
import pytest
from super_professeur.logos_omega_gpu_exam import adapter_manifest,evaluate,MODEL

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

@pytest.fixture
def adapter(tmp_path):
    p=tmp_path/"adapter";p.mkdir()
    (p/"adapter_config.json").write_text(json.dumps({"base_model_name_or_path":MODEL,
        "peft_type":"LORA","r":8,"target_modules":["q_proj","v_proj"]}))
    (p/"adapter_model.safetensors").write_bytes(b"synthetic test fixture")
    m={f.name:sha(f) for f in p.iterdir()}
    (p/"manifest.json").write_text(json.dumps(m))
    return p,sha(p/"manifest.json"),m

def test_manifest_is_pinned_and_tampering_rejected(adapter):
    p,h,m=adapter
    assert adapter_manifest(p,h)==m
    with pytest.raises(ValueError,match="commitment"):
        adapter_manifest(p,"0"*64)
    (p/"adapter_model.safetensors").write_bytes(b"modified")
    with pytest.raises(ValueError,match="hash mismatch"):
        adapter_manifest(p,h)

def test_manifest_rejects_unexpected_path(adapter):
    p,h,m=adapter
    m["../other"]="0"*64
    (p/"manifest.json").write_text(json.dumps(m))
    with pytest.raises(ValueError,match="Unexpected adapter files"):
        adapter_manifest(p,sha(p/"manifest.json"))

def test_eval_requires_permission_before_gpu_or_file_access(tmp_path):
    with pytest.raises(ValueError,match="authorization"):
        evaluate(tmp_path/"missing","0"*64,tmp_path/"missing_adapter","0"*64,
                 "0"*64,tmp_path/"output")
    assert not (tmp_path/"output").exists()


def test_gpu_rejects_private_metadata_before_adapter_or_cuda(tmp_path):
    rows=[{"id":format(i,"064x"),"prompt":"Question "+str(i),"parameters":[1,2]} for i in range(1200)]
    p=tmp_path/"private.json"
    p.write_text(json.dumps(rows))
    with pytest.raises(ValueError,match="question-only"):
        evaluate(p,sha(p),tmp_path/"missing_adapter","0"*64,"0"*64,tmp_path/"output",confirm=True)
    assert not (tmp_path/"output").exists()
