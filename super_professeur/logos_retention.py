"""Restore a verified experimental LoRA adapter and assess retention.

No automatic promotion, download, or training. Caller supplies trusted digests
from an independently retained report. Only the pinned SAPIENS architecture.
"""
import re
from pathlib import Path
from .sapiens_training import MODEL,REVISION,attach,tensor_digest
from .logos_reasoning_pilot import curriculum
from .logos_reasoning_verifier import verify

MAX_ADAPTER_BYTES=8*1024*1024

def _digest(value):
    if type(value) is not str or not re.fullmatch("[0-9a-f]{64}",value):
        raise ValueError("Expected SHA-256")
    return value

def restore(student,path,*,adapter_sha256,base_sha256):
    """Load only safetensors; reject mismatched shape, dtype and model identity.

    Use a fresh disposable student: failure after attaching invalidates that
    instance. The returned tensors remain experimental.
    """
    from safetensors import safe_open
    from safetensors.torch import load_file
    _digest(adapter_sha256);_digest(base_sha256)
    if student.name!=MODEL or student.revision!=REVISION:
        raise ValueError("Checkpoint identity mismatch")
    path=Path(path)
    if not path.is_file() or path.is_symlink() or path.stat().st_size>MAX_ADAPTER_BYTES:
        raise ValueError("Invalid adapter file")
    with safe_open(str(path),framework="pt",device="cpu") as f:
        metadata=f.metadata() or {}
        if metadata.get("model")!=MODEL or metadata.get("revision")!=REVISION:
            raise ValueError("Adapter metadata mismatch")
    stored=load_file(str(path),device="cpu")
    if tensor_digest(stored)!=adapter_sha256:
        raise ValueError("Adapter digest mismatch")
    adapters=attach(student.model,student.torch)
    frozen={n:p for n,p in student.model.named_parameters() if not p.requires_grad}
    if tensor_digest(frozen)!=base_sha256:
        raise ValueError("Frozen base digest mismatch")
    if set(stored)!=set(adapters):
        raise ValueError("Adapter names mismatch")
    for name,p in adapters.items():
        v=stored[name]
        if v.shape!=p.shape or v.dtype!=p.dtype or not student.torch.isfinite(v).all().item():
            raise ValueError("Invalid adapter tensor")
    with student.torch.no_grad():
        for name,p in adapters.items():
            p.copy_(stored[name].to(p.device))
    if tensor_digest(adapters)!=adapter_sha256 or tensor_digest(frozen)!=base_sha256:
        raise RuntimeError("Restored parameter integrity check failed")
    student.model.eval()
    return adapters

def retention(previous,candidate):
    """Re-score old and new raw outputs against identical trusted V3 questions.

    A regression is any previously correct answer or certified trace lost.
    Repeated transfer use is a retention diagnostic, not independent validation.
    """
    data=curriculum()
    result={}
    for split in ("development","transfer"):
        trusted=data[split]
        old,new=previous[split]["after"],candidate[split]["after"]
        ids=[r["id"] for r in trusted]
        if [r["id"] for r in old]!=ids or [r["id"] for r in new]!=ids:
            raise ValueError("Retention case mismatch")
        before=[verify(q,r["raw"]) for q,r in zip(trusted,old)]
        after=[verify(q,r["raw"]) for q,r in zip(trusted,new)]
        result[split]={"total":len(ids)}
        for metric in ("final_correct","trace_certified"):
            result[split][metric]={"previous":sum(r[metric] for r in before),
                                  "candidate":sum(r[metric] for r in after),
                                  "lost_ids":[i for i,b,a in zip(ids,before,after) if b[metric] and not a[metric]],
                                  "gained_ids":[i for i,b,a in zip(ids,before,after) if not b[metric] and a[metric]]}
    losses=sum(len(v[m]["lost_ids"]) for v in result.values() for m in ("final_correct","trace_certified"))
    return {"retention":result,"no_observed_regression":losses==0,
            "automatic_promotion":False,"external_quality_gate_passed":False,
            "scope":"strict V3 grammar; repeated diagnostic, not general retention proof"}
