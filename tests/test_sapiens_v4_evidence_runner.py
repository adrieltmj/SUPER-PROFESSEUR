import pytest
from super_professeur.sapiens_curriculum import digest
from super_professeur.sapiens_v4_rehearsal import corpus,plan
from super_professeur.sapiens_v4_evidence import generate,commitments,historical_prompts
from super_professeur.sapiens_v4_runner import ordered_rows,snapshot,restore_snapshot
from super_professeur.sapiens_v4_balanced import normalize

def test_frozen_disjoint_suites():
    sources=corpus();splits=generate(sources)
    dev,final=splits["development"],splits["final"]
    assert len(dev)==42 and len(final)==84
    assert not ({r["group"] for r in dev}&{r["group"] for r in final})
    assert len({normalize(r["prompt"]) for r in dev+final})==126
    assert not ({normalize(r["prompt"]) for r in dev+final}&historical_prompts(sources))
    assert commitments(splits)=={"development":digest(dev),"final":digest(final)}
    assert sum(r["critical"] for r in final)==12

def test_schedule_consumed_exactly():
    sources=corpus();batches=plan();rows=ordered_rows(sources,batches)
    assert [r["id"] for r in rows]==[x["id"] for b in batches for x in b]
    bad=[list(b) for b in batches];bad[0]=bad[1]
    with pytest.raises(ValueError):ordered_rows(sources,bad)

def test_real_tensor_rollback(tmp_path):
    torch=pytest.importorskip("torch")
    pytest.importorskip("safetensors")
    p={"adapter":torch.nn.Parameter(torch.tensor([1.,2.]))}
    h=snapshot(tmp_path/"before.safetensors",p)
    with torch.no_grad():p["adapter"].add_(3)
    restore_snapshot(torch,p,tmp_path/"before.safetensors",h)
    assert p["adapter"].detach().tolist()==[1.,2.]
    with pytest.raises(ValueError):restore_snapshot(torch,p,tmp_path/"before.safetensors","0"*64)
    with pytest.raises(FileExistsError):snapshot(tmp_path/"before.safetensors",p)
    from safetensors.torch import save_file
    wrong=tmp_path/"wrong.safetensors"
    save_file({"adapter":p["adapter"].detach()},str(wrong),metadata={"model":"wrong"})
    with pytest.raises(ValueError):restore_snapshot(torch,p,wrong,h)
    assert p["adapter"].detach().tolist()==[1.,2.]
