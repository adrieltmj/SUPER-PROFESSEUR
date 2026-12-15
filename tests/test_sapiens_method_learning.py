import pytest
from super_professeur.sapiens_method_learning import prepare_pairs,validate_weight,ranking_loss,mean_logprob,objective
from super_professeur.sapiens_curriculum_v3 import generate

@pytest.fixture(scope="module")
def splits():return generate()

def test_canonical_pairs(splits):
    rows=splits["train"]
    negative=prepare_pairs(rows)
    assert len(negative)==576
    assert all(a["prompt"]==b["prompt"] and a["rejected"]==b["chosen"] and a["chosen"]!=b["chosen"] for a,b in zip(rows,negative))

def test_eval_never_training(splits):
    with pytest.raises(ValueError):prepare_pairs(splits["validation"])
    with pytest.raises(ValueError):prepare_pairs(splits["train"][:-1]+splits["transfer"][:1])

@pytest.mark.parametrize("weight",[True,-1,1.1,float("nan"),float("inf"),"0.25"])
def test_invalid_weight(weight):
    with pytest.raises(ValueError):validate_weight(weight)

def test_valid_weight():
    assert validate_weight(0)==0 and validate_weight(.25)==.25

def test_ranking_prefers_correct():
    torch=pytest.importorskip("torch")
    p=torch.tensor([-1.0,-2.0],requires_grad=True)
    n=torch.tensor([-3.0,-3.0],requires_grad=True)
    loss=ranking_loss(torch,p,n)
    assert loss<ranking_loss(torch,n,p)
    loss.backward()
    assert (p.grad<0).all() and (n.grad>0).all()

def test_masked_completion():
    torch=pytest.importorskip("torch")
    logits=torch.zeros(1,4,3)
    labels=torch.tensor([[-100,-100,2,-100]])
    assert torch.allclose(mean_logprob(torch,logits,labels),torch.tensor([-1.0986123]))
    with pytest.raises(ValueError):mean_logprob(torch,logits,torch.full((1,4),-100))
