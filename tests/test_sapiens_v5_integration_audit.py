import pytest
from super_professeur.sapiens_v5_rate import RateController
from super_professeur.sapiens_v5_runner import perturbation_restore

def test_new_acquired_loss_keeps_baseline_counter_truthful():
    controller=RateController()
    for step in range(1,47):controller.rate(step)
    decision=controller.observe(46,[1.0]*46,0,0,False,best_losses=1)
    assert decision["baseline_losses"]==0 and decision["best_losses"]==1
    assert decision["restore_best"] and decision["reset_optimizer"]
    with pytest.raises(ValueError):controller.rate(47)
    controller.acknowledge_restore("a"*64,"a"*64,True)
    assert controller.rate(47)>0

def test_perturbation_restores_real_tensors(tmp_path):
    torch=pytest.importorskip("torch")
    pytest.importorskip("safetensors")
    from super_professeur.sapiens_training import tensor_digest
    adapters={"test":torch.nn.Parameter(torch.tensor([0.,2.,3.])),
              "other":torch.nn.Parameter(torch.tensor([4.,5.]))}
    before=tensor_digest(adapters)
    result=perturbation_restore(torch,adapters,tmp_path/"adapter.safetensors")
    assert result["before_sha256"]==result["restored_sha256"]==before==tensor_digest(adapters)
    assert result["perturbed_sha256"]!=before
