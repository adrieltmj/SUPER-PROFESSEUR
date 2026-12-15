import hashlib
import json
import struct
import zipfile
import pytest
from super_professeur.logos_archive import inspect_archive

def archive(tmp_path,entries):
    p=tmp_path/"fixture.zip"
    with zipfile.ZipFile(p,"w") as z:
        for name,data in entries:z.writestr(name,data)
    raw=p.read_bytes()
    return p,hashlib.sha256(raw).hexdigest(),len(raw),len(entries)

def tensor():
    h=json.dumps({"weight":{"dtype":"F32","shape":[2],"data_offsets":[0,8]}}).encode()
    return struct.pack("<Q",len(h))+h+b"\0"*8

def test_inventory_only(tmp_path):
    args=archive(tmp_path,[("adapter.safetensors",tensor()),("adapter_config.json","{}")])
    r=inspect_archive(*args)
    assert r["archive_integrity_verified"] and r["file_count"]==2
    assert r["files"][0]["safetensors"]["stored_elements"]==2
    assert not r["release_ready"] and not r["architecture_compatible"]
    assert not (tmp_path/"adapter.safetensors").exists()

@pytest.mark.parametrize("name",["../bad","/absolute","x/../bad","C:/bad","x\\bad"])
def test_unsafe_names(tmp_path,name):
    with pytest.raises(ValueError):inspect_archive(*archive(tmp_path,[(name,b"x")]))

def test_wrong_hash(tmp_path):
    p,h,n,c=archive(tmp_path,[("x",b"x")])
    with pytest.raises(ValueError):inspect_archive(p,"0"*64,n,c)

def test_invalid_tensor(tmp_path):
    with pytest.raises(ValueError):inspect_archive(*archive(tmp_path,[("x.safetensors",b"bad")]))

def test_casefold_collision(tmp_path):
    with pytest.raises(ValueError):inspect_archive(*archive(tmp_path,[("A",b"x"),("a",b"y")]))
