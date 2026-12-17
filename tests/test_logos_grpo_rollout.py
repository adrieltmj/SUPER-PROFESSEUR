from types import SimpleNamespace
import pytest
from super_professeur.logos_grpo_rollout import rollout_step
from super_professeur.logos_policy_optimization import PilotBudget, PilotGuard

def test_requires_permission():
    with pytest.raises(PermissionError):
        rollout_step(None,None,None,None,None,"Q","A",None)

@pytest.mark.parametrize("uniform",[False,True])
def test_tiny_rollout(uniform):
    torch=pytest.importorskip("torch")
    class Tiny(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.table=torch.nn.Parameter(torch.zeros(5,5))
        def forward(self,input_ids,attention_mask,use_cache):
            return SimpleNamespace(logits=self.table[input_ids])
        def generate(self,**kw):
            return torch.tensor([[1,2,4],[1,3,4]],device=self.table.device)
    class Tokenizer:
        eos_token_id=4
        pad_token_id=4
        def apply_chat_template(self,*args,**kw):
            return torch.tensor([[1]])
        def decode(self,ids,skip_special_tokens=True):
            return str(ids[0])
    model=Tiny()
    reference=Tiny().requires_grad_(False)
    optimizer=torch.optim.SGD(model.parameters(),lr=.1)
    guard=PilotGuard(PilotBudget(1,60),allow_training=True)
    before=model.table.detach().clone()
    result=rollout_step(model,reference,Tokenizer(),optimizer,guard,"Q","2",
        lambda answer,expected: uniform or answer==expected,group_size=2,
        max_new_tokens=2,allow_training=True)
    assert result["updated"] is not uniform
    assert torch.equal(before,model.table.detach()) is uniform
    assert guard.steps==int(not uniform)
    assert model.training
    assert reference.table.grad is None

def test_frozen_reference_required():
    torch=pytest.importorskip("torch")
    model=torch.nn.Linear(2,2)
    reference=torch.nn.Linear(2,2)
    guard=PilotGuard(PilotBudget(1,60),allow_training=True)
    with pytest.raises(ValueError,match="frozen"):
        rollout_step(model,reference,None,None,guard,"Q","A",None,allow_training=True)
