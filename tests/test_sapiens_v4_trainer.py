from collections import Counter
from types import SimpleNamespace
import pytest

from super_professeur import sapiens_v4_trainer as t


def test_full_schedule_is_balanced_and_reproducible():
    batches,manifest=t.schedule()
    assert manifest["examples"]==1472 and manifest["steps"]==368
    assert Counter(kind for kind,_ in batches)=={"legacy":176,"structural":96,"bilingual":96}
    assert all(len(rows)==4 for _,rows in batches)
    assert len({r["question"] for _,rows in batches for r in rows})==1472
    validation=t.generate()["validation"]
    assert not {r["question"] for r in validation}&{r["question"] for _,rows in batches for r in rows}
    assert t.schedule()==(batches,manifest)


def test_real_optimizer_freezes_base_and_obeys_stop(monkeypatch):
    torch=pytest.importorskip("torch")
    class Tiny(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.q_proj=torch.nn.Linear(3,3,bias=False)
        def forward(self,x):
            return self.q_proj(x)
    provider=SimpleNamespace(torch=torch,model=Tiny())
    monkeypatch.setattr(t,"schedule",lambda:([("legacy",[{}]*4)]*64,{"examples":256}))
    def loss(p,kind,rows,device):
        value=p.model(torch.ones(4,3)).square().mean()
        return value,{"sft":value}
    monkeypatch.setattr(t,"batch_loss",loss)
    saved=[]; selected=[]
    def checkpoint(step,adapters):
        assert all(p.requires_grad for p in adapters.values())
        saved.append(step)
        return "a"*64
    def select(step,pin):
        selected.append((step,pin))
        return True
    _,report=t.train(provider,device="cpu",checkpoint=checkpoint,select=select)
    assert saved==[16,32] and selected==[(32,"a"*64)]
    assert report["completed_steps"]==32 and report["early_stopped"]
    assert report["base_unchanged"] and report["adapter_before_sha256"]!=report["adapter_after_sha256"]
    assert not report["automatic_promotion"]


def test_required_callbacks():
    with pytest.raises(ValueError):t.train(None,device="cpu",checkpoint=None,select=None)
