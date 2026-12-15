from types import SimpleNamespace
import pytest
from super_professeur.sapiens_v3_device import check_device, MIN_FREE_BYTES
from super_professeur.sapiens_v3_model import V3Model


def fake_torch(available=True, count=1, free=MIN_FREE_BYTES):
    return SimpleNamespace(cuda=SimpleNamespace(
        is_available=lambda:available, device_count=lambda:count,
        mem_get_info=lambda index:(free,2*MIN_FREE_BYTES)))


def test_cpu_default_without_cuda():
    assert check_device(object(),"cpu")=="cpu"


@pytest.mark.parametrize("device",["cuda","cuda:1","mps","auto",None])
def test_unsupported_device(device):
    with pytest.raises(ValueError):check_device(fake_torch(),device)


def test_cuda_admission():
    assert check_device(fake_torch(),"cuda:0")=="cuda:0"
    for torch in (fake_torch(available=False),fake_torch(count=0),
                  fake_torch(free=MIN_FREE_BYTES-1)):
        with pytest.raises(RuntimeError):check_device(torch,"cuda:0")


class Inputs:
    def to(self,device):return device


@pytest.mark.parametrize("device",["cpu","cuda:0"])
def test_inputs_follow_actual_parameters(device):
    instance=object.__new__(V3Model)
    instance.model=SimpleNamespace(parameters=lambda:[SimpleNamespace(device=device)])
    assert instance._place_inputs(Inputs())==device


def test_mixed_model_placement_rejected():
    instance=object.__new__(V3Model)
    instance.model=SimpleNamespace(parameters=lambda:[
        SimpleNamespace(device="cpu"),SimpleNamespace(device="cuda:0")])
    with pytest.raises(RuntimeError):instance._place_inputs(Inputs())


def test_real_cuda_completion_loss_if_available():
    torch=pytest.importorskip("torch")
    if not torch.cuda.is_available():pytest.skip("Physical CUDA unavailable")
    from super_professeur.sapiens_contrastive_v3 import completion_nll, contrast_objective
    from math import log
    class Tiny(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.embedding=torch.nn.Embedding(8,8)
            torch.nn.init.zeros_(self.embedding.weight)
        def forward(self,input_ids,**kw):
            return SimpleNamespace(logits=self.embedding(input_ids))
    model=Tiny().to("cuda:0")
    a=completion_nll(model,torch,[([1,3,2],[-100,3,2])],0,"cuda:0")
    b=completion_nll(model,torch,[([1,4,2],[-100,4,2])],0,"cuda:0")
    assert a.item()==pytest.approx(log(8))
    loss,_,_=contrast_objective(torch,a,b)
    loss.backward()
    assert model.embedding.weight.grad.is_cuda
    assert torch.isfinite(model.embedding.weight.grad).all()
