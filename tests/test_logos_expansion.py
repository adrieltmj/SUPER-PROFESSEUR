import pytest
from super_professeur.logos_expansion import curriculum_v4,worked
from super_professeur.logos_intensive import normalize
from super_professeur.logos_adaptive import _answer

def test_balanced_replay_expansion():
    d=curriculum_v4()
    assert [len(d[s]) for s in ("replay","train","validation","transfer")]==[48,48,8,8]
    assert {r["topic"] for r in d["replay"]}=={"linear_equation","mean"}
    for s in ("train","validation","transfer"):
        assert {r["topic"] for r in d[s]}=={"fraction_addition","kinetic_energy"}
        for r in d[s]:
            assert _answer(normalize(r["chosen"]),r["topic"])==_answer(r["expected"],r["topic"])
            assert _answer(r["expected"],r["topic"]) is not None
    ids=[r["id"] for rows in d.values() for r in rows]
    assert len(ids)==len(set(ids))

def test_resume_requires_exact_keys():
    torch=pytest.importorskip("torch")
    from types import SimpleNamespace
    from super_professeur.sapiens_training import train,attach,tensor_digest
    class Tiny(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.q_proj=torch.nn.Linear(8,8)
    m=Tiny()
    adapters=attach(m,torch)
    student=SimpleNamespace(model=m,torch=torch)
    base=tensor_digest({n:p for n,p in m.named_parameters() if not p.requires_grad})
    with pytest.raises(ValueError,match="Resume digest"):
        train(student,[{}],resume={"adapter_sha256":"0"*64,"base_sha256":base})
    assert tensor_digest(adapters)!="0"*64
