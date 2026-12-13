import json
import struct
import pytest
from super_professeur.sapiens_environment import tensor_header,digest_file,inventory,host,audit,PINS

def tiny(path,header,payload=b"\0"*8):
    raw=json.dumps(header).encode();path.write_bytes(struct.pack("<Q",len(raw))+raw+payload)

def test_tensor_header_exact_size(tmp_path):
    p=tmp_path/"test.safetensors"
    tiny(p,{"a":{"dtype":"BF16","shape":[2,2],"data_offsets":[0,8]}})
    assert tensor_header(p)=={"a":4}
    assert digest_file(p)["bytes"]==p.stat().st_size
    assert len(digest_file(p)["sha256"])==64

@pytest.mark.parametrize("record",[
    {"dtype":"F32","shape":[2,2],"data_offsets":[0,8]},
    {"dtype":"BF16","shape":[2,2],"data_offsets":[0,7]},
    {"dtype":"BF16","shape":[True,2],"data_offsets":[0,8]},
    {"dtype":"BF16","shape":[1,2],"data_offsets":[4,8]},
    {"dtype":"BF16","shape":[2,2],"data_offsets":[-1,7]},
])
def test_reject_bad_tensor_header(tmp_path,record):
    p=tmp_path/"bad.safetensors";tiny(p,{"a":record})
    with pytest.raises(ValueError):tensor_header(p)

def test_overlapping_tensors(tmp_path):
    p=tmp_path/"bad.safetensors";r={"dtype":"BF16","shape":[2,2],"data_offsets":[0,8]}
    tiny(p,{"a":r,"b":r})
    with pytest.raises(ValueError,match="Overlapping"):tensor_header(p)

def test_symlink_rejected(tmp_path):
    p=tmp_path/"real";p.write_text("test")
    link=tmp_path/"link";link.symlink_to(p)
    with pytest.raises(ValueError,match="regular"):digest_file(link)

def test_allowlist_and_host(tmp_path):
    with pytest.raises(ValueError,match="allowlist"):inventory(tmp_path)
    h=host(tmp_path)
    assert h["required_direct_versions"]==PINS and not h["gpu_probed"]
    assert not h["full_environment_locked"]
    with pytest.raises(ValueError,match="digest"):audit(tmp_path,"wrong")
