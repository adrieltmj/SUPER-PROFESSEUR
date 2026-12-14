import json
import pytest
from super_professeur.logos_omega_gpu_recover import shard_manifest

def test_cached_shard_manifest(tmp_path):
    names=["a.safetensors","b.safetensors"]
    weights={"weight.a":names[0],"weight.b":names[1]}
    (tmp_path/"model.safetensors.index.json").write_text(json.dumps({"weight_map":weights}))
    for name in names:
        (tmp_path/name).write_bytes(b"1234")
    m,files=shard_manifest(tmp_path,expected_bytes=8,expected_shards=2)
    assert m==weights
    assert sum(v["expected_tensors"] for v in files.values())==2
    with pytest.raises(ValueError,match="size"):
        shard_manifest(tmp_path,expected_bytes=7,expected_shards=2)
    (tmp_path/names[0]).unlink()
    with pytest.raises(ValueError,match="Missing"):
        shard_manifest(tmp_path,expected_bytes=8,expected_shards=2)

def test_reject_path_escape(tmp_path):
    (tmp_path/"model.safetensors.index.json").write_text(json.dumps({"weight_map":{"x":"../other.safetensors"}}))
    with pytest.raises(ValueError,match="layout"):
        shard_manifest(tmp_path,expected_bytes=1,expected_shards=1)
