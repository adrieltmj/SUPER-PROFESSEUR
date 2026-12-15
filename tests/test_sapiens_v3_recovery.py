import hashlib
import json
from pathlib import Path
import pytest

from super_professeur.sapiens_training import MODEL, REVISION, RANK, ALPHA
from super_professeur.sapiens_v3_recovery import verify_snapshot, install_weights

CORPUS="a"*64


def sample(tmp_path):
    folder=tmp_path/"step-0016"
    folder.mkdir()
    # Header-only structural fixture; no tensor loading claimed.
    header=json.dumps({"__metadata__":{"model":MODEL,"revision":REVISION,
        "rank":str(RANK),"alpha":str(ALPHA),"corpus_sha256":CORPUS}}).encode()
    data=len(header).to_bytes(8,"little")+header
    sha=hashlib.sha256(data).hexdigest()
    (folder/"adapter.safetensors").write_bytes(data)
    meta={"step":16,"adapter_sha256":sha,"bytes":len(data),"corpus_sha256":CORPUS,
          "final_training_snapshot":False,"optimizer_state_saved":False,
          "resumable_training":False,"qualified":False}
    (folder/"manifest.json").write_text(json.dumps(meta))
    return folder,sha,meta


def test_pinned_snapshot(tmp_path):
    folder,sha,meta=sample(tmp_path)
    assert verify_snapshot(folder,CORPUS,sha)[1]==meta
    with pytest.raises(ValueError):verify_snapshot(folder,CORPUS,"0"*64)
    with pytest.raises(ValueError):verify_snapshot(folder,"b"*64,sha)


def test_changed_file_rejected(tmp_path):
    folder,sha,_=sample(tmp_path)
    with (folder/"adapter.safetensors").open("ab") as stream:stream.write(b"x")
    with pytest.raises(ValueError):verify_snapshot(folder,CORPUS,sha)


@pytest.mark.parametrize("key,value",[("qualified",True),("step",17),
                                      ("bytes",1),("resumable_training",True)])
def test_tampered_manifest_rejected(tmp_path,key,value):
    folder,sha,meta=sample(tmp_path)
    meta[key]=value
    (folder/"manifest.json").write_text(json.dumps(meta))
    with pytest.raises(ValueError):verify_snapshot(folder,CORPUS,sha)


def test_partial_snapshot_rejected(tmp_path):
    folder,sha,_=sample(tmp_path)
    partial=folder.with_name(folder.name+".partial")
    folder.rename(partial)
    with pytest.raises(ValueError):verify_snapshot(partial,CORPUS,sha)


def test_real_tensor_roundtrip(tmp_path):
    torch=pytest.importorskip("torch")
    pytest.importorskip("safetensors")
    from safetensors.torch import load
    from super_professeur.sapiens_training import attach
    from super_professeur.sapiens_v3_worker import save_snapshot
    class Tiny(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.q_proj=torch.nn.Linear(4,4)
            self.v_proj=torch.nn.Linear(4,4)
    source=Tiny()
    params=attach(source,torch)
    with torch.no_grad():
        for p in params.values():p.fill_(0.25)
    manifest=save_snapshot(tmp_path,params,16,CORPUS)
    data,_=verify_snapshot(tmp_path/"step-0016",CORPUS,manifest["adapter_sha256"])
    target=Tiny()
    install_weights(target,torch,load(data))
    for name,p in target.named_parameters():
        if name in params:
            assert torch.equal(p,params[name])
        assert not p.requires_grad
    assert not target.training
    bad=load(data)
    bad.pop(next(iter(bad)))
    with pytest.raises(ValueError):install_weights(Tiny(),torch,bad)
    bad=load(data)
    bad[next(iter(bad))].fill_(float("nan"))
    with pytest.raises(ValueError):install_weights(Tiny(),torch,bad)
