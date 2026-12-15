import pytest
from fractions import Fraction
from super_professeur import sapiens_v4_structure as s
from super_professeur.sapiens_training import score


def test_grammar_distinguishes_noncommutative_roles():
    assert len(s.grammar())==18
    assert s.structure("N2*N1+N3")==s.structure("N1*N2+N3")
    assert s.structure("N2/N1+N3")!=s.structure("N1/N2+N3")
    with pytest.raises(ValueError):s.structure("N1*N1+N3")


def test_structural_alternatives_never_match_answer():
    splits=s.generate()
    records,manifest=s.build(splits["train"])
    assert manifest["rows"]==384
    assert manifest["negative_types"]["sign"]==384
    assert not manifest["automatic_promotion"]
    by_id={r["id"]:r for r in splits["train"]}
    for record in records:
        row=by_id[record["id"]]
        for text in record["negatives"].values():
            assert s.value(s.structure(text),row["values"])!=Fraction(row["expected"])
            assert score(text,row)["candidate"]
            assert not score(text,row)["correct"]
    with pytest.raises(ValueError):s.build(splits["validation"])


def test_hardest_negative_objective_and_mask():
    torch=pytest.importorskip("torch")
    positive=torch.tensor([1.,2.],requires_grad=True)
    negative=torch.tensor([[2.,0.8,0.],[4.,3.,0.]],requires_grad=True)
    mask=torch.tensor([[True,True,False],[True,True,False]])
    loss,sft,contrast=s.objective(torch,positive,negative,mask)
    assert sft.item()==pytest.approx(1.5)
    assert contrast.item()==pytest.approx(0.35)
    assert loss.item()==pytest.approx(1.5875)
    loss.backward()
    assert positive.grad.tolist()==pytest.approx([0.625,0.5])
    assert negative.grad[0].tolist()==pytest.approx([0.,-0.125,0.])
    assert negative.grad[1].tolist()==pytest.approx([0.,0.,0.])
    with pytest.raises(ValueError):s.objective(torch,positive,negative,torch.zeros_like(mask))
