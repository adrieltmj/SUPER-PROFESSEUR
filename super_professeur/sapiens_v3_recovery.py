"""Read-only V3 checkpoint verification and experimental offline recovery."""
import hashlib
import json
import re
from pathlib import Path

from .sapiens_training import MODEL, REVISION, RANK, ALPHA, attach
from .sapiens_qualified_integration import checked_adapter

MAX_MANIFEST = 16384
MAX_STEP = 176


def verify_snapshot(directory, expected_corpus, expected_sha):
    """Require independently supplied pins, not only adjacent manifest claims."""
    for value in (expected_corpus,expected_sha):
        if not isinstance(value,str) or not re.fullmatch(r"[0-9a-f]{64}",value):
            raise ValueError("Expected externally supplied SHA-256 pins")
    directory=Path(directory)
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError("Expected a committed local snapshot directory")
    name=directory.name
    if name!="final" and not re.fullmatch(r"step-[0-9]{4}",name):
        raise ValueError("Partial or unknown snapshot directory")
    manifest_path=directory/"manifest.json"
    adapter_path=directory/"adapter.safetensors"
    if any(p.is_symlink() or not p.is_file() for p in (manifest_path,adapter_path)):
        raise ValueError("Missing or linked snapshot file")
    with manifest_path.open("rb") as stream:
        raw=stream.read(MAX_MANIFEST+1)
    if len(raw)>MAX_MANIFEST:
        raise ValueError("Snapshot manifest exceeds bound")
    meta=json.loads(raw)
    if not isinstance(meta,dict) or set(meta)!={"step","adapter_sha256","bytes","corpus_sha256",
            "final_training_snapshot","optimizer_state_saved","resumable_training","qualified"}:
        raise ValueError("Unexpected snapshot manifest")
    step=meta["step"]
    if type(step) is not int or not 1<=step<=MAX_STEP:
        raise ValueError("Invalid snapshot step")
    if name!="final" and name!=f"step-{step:04d}":
        raise ValueError("Snapshot name and step disagree")
    if meta["final_training_snapshot"] is not (name=="final") or (name=="final" and step!=MAX_STEP):
        raise ValueError("Incorrect final snapshot marker")
    if any(meta[key] is not False for key in ("optimizer_state_saved","resumable_training","qualified")):
        raise ValueError("Unexpected snapshot qualification or resume claim")
    if meta["corpus_sha256"]!=expected_corpus or meta["adapter_sha256"]!=expected_sha:
        raise ValueError("Snapshot pins disagree")
    data=checked_adapter(adapter_path,expected_sha)
    if type(meta["bytes"]) is not int or meta["bytes"]!=len(data):
        raise ValueError("Snapshot byte count mismatch")
    header_size=int.from_bytes(data[:8],"little")
    if not 2<=header_size<=min(65536,len(data)-8):
        raise ValueError("Invalid safetensors header size")
    header=json.loads(data[8:8+header_size])
    expected={"model":MODEL,"revision":REVISION,"rank":str(RANK),"alpha":str(ALPHA),
              "corpus_sha256":expected_corpus}
    if not isinstance(header,dict) or header.get("__metadata__")!=expected:
        raise ValueError("V3 metadata mismatch")
    return data,meta


def install_weights(model,torch,loaded):
    """Check the entire tensor set before copying onto a disposable model."""
    params=attach(model,torch)
    if set(loaded)!=set(params):
        raise ValueError("Adapter tensor names mismatch")
    for name,p in params.items():
        value=loaded[name]
        if value.shape!=p.shape or value.dtype!=p.dtype or not torch.isfinite(value).all().item():
            raise ValueError("Adapter tensor shape, dtype or finite check failed")
    with torch.no_grad():
        for name,p in params.items():
            p.copy_(loaded[name])
            p.requires_grad_(False)
    model.eval()


def recover(directory,expected_corpus,expected_sha):
    from .sapiens_curriculum_v3 import generate,validate
    from .sapiens_v3_model import V3Model
    from safetensors.torch import load
    if validate(generate())["corpus_sha256"]!=expected_corpus:
        raise ValueError("Snapshot belongs to a different V3 corpus")
    data,meta=verify_snapshot(directory,expected_corpus,expected_sha)
    loaded=load(data)
    model=V3Model(MODEL,REVISION,allow_download=False)
    install_weights(model.model,model.torch,loaded)
    return model,{"adapter_sha256":hashlib.sha256(data).hexdigest(),"step":meta["step"],
                  "experimental_recovery":True,"resumable_training":False,
                  "independent_qualification":False,"automatic_promotion":False}
