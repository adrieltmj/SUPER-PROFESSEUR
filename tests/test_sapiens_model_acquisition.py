from copy import deepcopy
from hashlib import sha1,sha256
import pytest
from super_professeur.sapiens_model_acquisition import manifest_from_info,validate_manifest,verify_file,ARTIFACTS,REVISION,checksum

def fixture():
    files=[]
    for n in ARTIFACTS:
        size=2_600_000_000 if n.endswith(".safetensors") else 100
        r={"rfilename":n,"size":size,"blob_id":"a"*40}
        if n.endswith(".safetensors"):r["lfs"]={"size":size,"sha256":"b"*64}
        files.append(r)
    return {"sha":REVISION,"siblings":files}

def test_pinned_manifest():
    m=manifest_from_info(fixture())
    assert validate_manifest(m,m["sha256"])==7_800_000_900
    assert len(m["files"])==12
    assert all(r["algorithm"]=="sha256" for n,r in m["files"].items() if n.endswith(".safetensors"))

@pytest.mark.parametrize("case",["wrong_revision","missing","duplicate","bad_lfs","wrong_lfs_size","huge_metadata"])
def test_bad_publisher_metadata(case):
    info=fixture();rows=info["siblings"];weight=next(r for r in rows if r["rfilename"].endswith(".safetensors"))
    if case=="wrong_revision":info["sha"]="main"
    elif case=="missing":rows.pop()
    elif case=="duplicate":rows.append(rows[0])
    elif case=="bad_lfs":weight.pop("lfs")
    elif case=="wrong_lfs_size":weight["lfs"]["size"]=1
    else:next(r for r in rows if r["rfilename"]=="README.md")["size"]=30*1024*1024
    with pytest.raises(ValueError):manifest_from_info(info)

def test_rehashed_invalid_manifest_still_rejected():
    m=manifest_from_info(fixture())
    m["files"]["unsafe.py"]={"bytes":1,"algorithm":"git-blob-sha1","digest":"a"*40}
    m["sha256"]=checksum({k:v for k,v in m.items() if k!="sha256"})
    with pytest.raises(ValueError,match="allowlist"):validate_manifest(m,m["sha256"])

def test_external_commitment_and_streaming_hash(tmp_path):
    m=manifest_from_info(fixture());old=m["sha256"];m["files"]["LICENSE"]["digest"]="b"*40
    with pytest.raises(ValueError,match="commitment"):validate_manifest(m,old)
    p=tmp_path/"sample";raw=b"hello";p.write_bytes(raw)
    h=sha256(raw).hexdigest();git=sha1(b"blob 5\0"+raw).hexdigest()
    for alg,d in (("sha256",h),("git-blob-sha1",git)):
        assert verify_file(p,{"bytes":5,"algorithm":alg,"digest":d})=={"bytes":5,"sha256":h}
    p.write_bytes(b"world")
    with pytest.raises(ValueError,match="digest mismatch"):verify_file(p,{"bytes":5,"algorithm":"sha256","digest":h})
