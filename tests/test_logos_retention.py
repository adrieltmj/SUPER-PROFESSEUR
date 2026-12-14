from types import SimpleNamespace
import pytest
from super_professeur.logos_reasoning_pilot import curriculum
from super_professeur.logos_retention import retention,restore
from super_professeur.sapiens_training import MODEL,REVISION,attach,tensor_digest

def report():
    d=curriculum()
    return {s:{"after":[{"id":r["id"],"raw":r["chosen"]} for r in d[s]]}
            for s in ("development","transfer")}

def test_retention_detects_losses():
    a,b=report(),report()
    assert retention(a,b)["no_observed_regression"]
    b["transfer"]["after"][0]["raw"]="Answer: 0"
    result=retention(a,b)
    assert not result["no_observed_regression"]
    assert len(result["retention"]["transfer"]["trace_certified"]["lost_ids"])==1
    assert not result["automatic_promotion"]
    b["transfer"]["after"].reverse()
    with pytest.raises(ValueError):
        retention(a,b)

def test_restore_roundtrip_and_bad_digest(tmp_path):
    torch=pytest.importorskip("torch")
    st=pytest.importorskip("safetensors.torch")
    class Tiny(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.q_proj=torch.nn.Linear(16,16)
            self.v_proj=torch.nn.Linear(16,16)
    def student():
        torch.manual_seed(7)
        return SimpleNamespace(model=Tiny(),torch=torch,name=MODEL,revision=REVISION)
    s=student()
    adapters=attach(s.model,torch)
    with torch.no_grad():
        for p in adapters.values():
            p.fill_(0.125)
    base=tensor_digest({n:p for n,p in s.model.named_parameters() if not p.requires_grad})
    digest=tensor_digest(adapters)
    path=tmp_path/"adapter.safetensors"
    st.save_file({n:p.detach().cpu().contiguous() for n,p in adapters.items()},str(path),
                 metadata={"model":MODEL,"revision":REVISION})
    restored=restore(student(),path,adapter_sha256=digest,base_sha256=base)
    assert tensor_digest(restored)==digest
    with pytest.raises(ValueError,match="Adapter digest"):
        restore(student(),path,adapter_sha256="0"*64,base_sha256=base)
    with pytest.raises(ValueError,match="Frozen base"):
        restore(student(),path,adapter_sha256=digest,base_sha256="0"*64)
