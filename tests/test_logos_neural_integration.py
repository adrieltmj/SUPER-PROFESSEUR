import hashlib
from types import SimpleNamespace
import pytest
from super_professeur.logos_neural_integration import (
    checkpoint_inventory, pilot_readiness, completion_logprobs, policy_update)
from super_professeur.logos_policy_optimization import PilotBudget, PilotGuard

def test_checkpoint(tmp_path):
    p=tmp_path/"config.json"
    p.write_bytes(b"{}")
    h=hashlib.sha256(b"{}").hexdigest()
    result=checkpoint_inventory(tmp_path,{"config.json":h})
    assert result["files_verified"]==1
    assert not result["training_authorized"]
    with pytest.raises(ValueError,match="checksum"):
        checkpoint_inventory(tmp_path,{"config.json":"0"*64})

def test_path_escape(tmp_path):
    with pytest.raises(ValueError):
        checkpoint_inventory(tmp_path,{"../config.json":"0"*64})

def test_readiness():
    result=pilot_readiness()
    assert len(result["missing"])==8
    result=pilot_readiness(**{k:True for k in result["missing"]})
    assert result["ready_for_operator_review"]
    assert not result["training_authorized"]

def test_permission():
    with pytest.raises(PermissionError):
        policy_update(None,None,None,None,None,None,None,None,None)

def test_real_tiny_policy_step():
    torch=pytest.importorskip("torch")
    class Tiny(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.table=torch.nn.Parameter(torch.zeros(4,4))
        def forward(self,input_ids,attention_mask,use_cache):
            return SimpleNamespace(logits=self.table[input_ids])
    model=Tiny()
    ids=torch.tensor([[0,1,2],[0,2,3]])
    att=torch.ones_like(ids)
    completion=torch.tensor([[False,True,True],[False,True,True]])
    old,_=completion_logprobs(model,ids,att,completion)
    old=old.detach()
    optimizer=torch.optim.SGD(model.parameters(),lr=.01)
    guard=PilotGuard(PilotBudget(1,60),allow_training=True)
    before=model.table.detach().clone()
    result=policy_update(model,optimizer,guard,ids,att,completion,old,old,[1,0],allow_training=True)
    assert result["step"]==1
    assert not torch.equal(before,model.table.detach())
    assert not result["qualified"]
