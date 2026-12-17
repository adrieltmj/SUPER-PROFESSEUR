import pytest
from super_professeur.logos_policy_optimization import policy_loss, PilotBudget, PilotGuard, validate_resume

def test_budget_and_permission():
    with pytest.raises(PermissionError):
        PilotGuard(PilotBudget(2,60))
    guard=PilotGuard(PilotBudget(2,60),allow_training=True)
    guard.before_step()
    guard.before_step()
    with pytest.raises(TimeoutError):
        guard.before_step()

@pytest.mark.parametrize("steps,seconds",[(0,60),(101,60),(1,1801),(1,float("nan"))])
def test_bad_budget(steps,seconds):
    with pytest.raises(ValueError):
        PilotBudget(steps,seconds)

def test_resume():
    m=dict(base_sha256="a"*64,corpus_sha256="b"*64,tokenizer_sha256="c"*64,adapter_sha256="d"*64,step=2)
    assert validate_resume(m,dict(m))
    with pytest.raises(ValueError):
        validate_resume(m,dict(m,step=3))

def test_policy_gradient():
    torch=pytest.importorskip("torch")
    current=torch.zeros((2,2),requires_grad=True)
    old=torch.zeros_like(current)
    ref=torch.zeros_like(current)
    mask=torch.ones_like(current,dtype=torch.bool)
    loss=policy_loss(current,old,ref,mask,[1,0])
    loss.backward()
    assert torch.isfinite(current.grad).all()
    assert (current.grad[0]<0).all()
    assert (current.grad[1]>0).all()

def test_empty_completion():
    torch=pytest.importorskip("torch")
    x=torch.zeros((2,2))
    with pytest.raises(ValueError):
        policy_loss(x,x,x,torch.zeros_like(x,dtype=torch.bool),[1,0])
