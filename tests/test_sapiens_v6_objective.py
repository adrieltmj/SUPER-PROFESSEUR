from fractions import Fraction
import math
import pytest
from super_professeur.sapiens_v6_objective import plan,scalar_objective,objective

BATCH=[{"source":s,"id":str(i)} for i,s in enumerate(("v1","corrective","direct_v3","corrective"))]

def test_equal_source_and_example_weight():
    w,c=plan(BATCH,"supervised")
    assert w==(Fraction(1,4),)*4 and c==0
    assert scalar_objective(BATCH,"supervised",[1,2,3,4])["total"]==2.5
    assert scalar_objective(BATCH,"contrastive",[1,2,3,4],[(0,2)])["total"]==pytest.approx(2.55)
    assert scalar_objective(BATCH,"contrastive",[1,2,3,4],[(0,2),(1,2)])["total"]==pytest.approx(2.6)

def test_fail_closed():
    for batch in (BATCH[:3],[BATCH[0]]*4,[{**x,"source":"final"} for x in BATCH]):
        with pytest.raises(ValueError):plan(batch,"supervised")
    with pytest.raises(ValueError):plan(BATCH,"unknown")
    with pytest.raises(ValueError):scalar_objective(BATCH,"supervised",[1]*4,[(0,1)])
    for pairs in ([(0,1),(0,1)],[(4,1)],[(True,1)],[(0,float("nan"))]):
        with pytest.raises(ValueError):scalar_objective(BATCH,"contrastive",[1]*4,pairs)
    with pytest.raises(ValueError):scalar_objective(BATCH,"supervised",[1,2,3,float("inf")])

def test_differentiable_length_normalized_objective():
    torch=pytest.importorskip("torch")
    logits=torch.zeros((4,5,3),requires_grad=True)
    labels=torch.tensor([[-100,1,-100,-100,-100],[-100,1,2,0,1],[-100,-100,2,1,-100],[-100,0,1,2,-100]])
    total,report=objective(torch,BATCH,"supervised",logits,labels)
    assert total.item()==pytest.approx(math.log(3))
    total.backward()
    assert logits.grad is not None and torch.isfinite(logits.grad).all()
    neg=torch.zeros((1,3,3),requires_grad=True)
    total,report=objective(torch,BATCH,"contrastive",logits,labels,indices=(0,),negative_logits=neg,negative_labels=torch.tensor([[-100,2,1]]))
    expected=scalar_objective(BATCH,"contrastive",[math.log(3)]*4,[(0,math.log1p(math.exp(.2)))])
    assert total.item()==pytest.approx(expected["total"])
    total.backward()
    assert neg.grad is not None and torch.isfinite(neg.grad).all()


def test_canonical_anchor_sources():
    from super_professeur.sapiens_v5_retention import COUNTS
    from super_professeur.sapiens_v6_objective import ANCHORS
    assert ANCHORS==set(COUNTS)
