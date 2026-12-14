import hashlib
import json
import struct
import pytest
from super_professeur import logos_v3_offline_restore as r


def fixture(path,meta,data):
    h=json.dumps(meta).encode()
    path.write_bytes(struct.pack("<Q",len(h))+h+data)
    return path


def test_serialized_digest(tmp_path):
    data=struct.pack("<ff",1,2)
    p=fixture(tmp_path/"x",{"x":{"dtype":"F32","shape":[2],"data_offsets":[0,8]}},data)
    assert r.tensor_digest(p)=={"tensors":1,"parameters":2,
        "serialized_parameter_sha256":hashlib.sha256(b"x\0torch.float32\0(2,)\0"+data).hexdigest()}


def test_invalid_offsets(tmp_path):
    p=fixture(tmp_path/"x",{"x":{"dtype":"F32","shape":[2],"data_offsets":[0,4]}},b"1234")
    with pytest.raises(ValueError,match="size mismatch"):
        r.tensor_digest(p)


def test_overlapping_tensors(tmp_path):
    m={"dtype":"F32","shape":[1],"data_offsets":[0,4]}
    p=fixture(tmp_path/"x",{"x":m,"y":m},b"1234")
    with pytest.raises(ValueError,match="Overlapping"):
        r.tensor_digest(p)


def test_missing_pinned_manifest(tmp_path):
    with pytest.raises(ValueError,match="Exactly one"):
        r.inspect(tmp_path)
