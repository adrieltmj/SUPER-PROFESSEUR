import pytest
from collections import Counter
from super_professeur import sapiens_v4_bilingual as b
from super_professeur.sapiens_training import score


def test_bilingual_groups_are_balanced_and_isolated():
    groups,manifest=b.build()
    assert len(groups)==96 and manifest["rows"]==384
    assert manifest["languages"]=={"en":192,"fr":192}
    seen={r["question"] for g in (b.v1,b.v2,b.v3,b.generate) for rs in g().values() for r in rs}
    seen.update(r["question"] for r in b.diagnostic_rows(b.diagnostics()))
    cells=Counter()
    for group in groups:
        assert [(r["language"],r["sign"]) for r in group]==[("en",1),("en",-1),("fr",1),("fr",-1)]
        assert len({r["bilingual_id"] for r in group})==1
        assert all(r["semantic_roles"]==group[0]["semantic_roles"] for r in group)
        assert group[0]["expected"]==group[2]["expected"]
        assert group[1]["expected"]==group[3]["expected"]
        for r in group:
            assert r["question"] not in seen
            seen.add(r["question"])
            assert score(r["chosen"],r)["correct"]
            assert not score(r["rejected"],r)["correct"]
        cells[(group[0]["family"],group[0]["variant"],group[0]["magnitude"])]+=1
    assert len(cells)==12 and set(cells.values())=={8}
    assert b.canonical(groups)==manifest
    with pytest.raises(ValueError):b.canonical(groups[:-1])


def test_bilingual_loss_and_gradient():
    torch=pytest.importorskip("torch")
    pos=torch.ones((1,2,2),requires_grad=True)
    neg=torch.tensor([[[2.,2.],[1.,1.]]],requires_grad=True)
    loss,sft,contrast,consistency=b.objective(torch,pos,neg)
    assert sft.item()==pytest.approx(1)
    assert contrast.item()==pytest.approx(.25)
    assert consistency.item()==pytest.approx(.5)
    assert loss.item()==pytest.approx(1.1125)
    loss.backward()
    assert torch.isfinite(pos.grad).all() and torch.isfinite(neg.grad).all()
    assert neg.grad[0,1,0].item()<0
    with pytest.raises(ValueError):b.objective(torch,pos[0],neg[0])
