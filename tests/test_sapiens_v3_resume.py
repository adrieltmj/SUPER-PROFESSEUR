import hashlib
import json
import pytest

from super_professeur.sapiens_v3_resume import save,restore,configuration,validate_history


def test_reject_inconsistent_progress():
    with pytest.raises(ValueError):validate_history([],1,176)
    with pytest.raises(ValueError):validate_history([{"loss":float("nan"),"sft":1.,"contrast":0.}],1,176)


def test_adamw_rng_continuation_roundtrip(tmp_path):
    torch=pytest.importorskip("torch")
    pytest.importorskip("safetensors")
    torch.manual_seed(17)
    config=configuration(torch,"cpu","a"*64,"b"*64,3)
    p=torch.nn.Parameter(torch.tensor([1.,2.]))
    optimizer=torch.optim.AdamW([p],lr=config["lr"],foreach=False,fused=False)
    history=[]
    def step(parameter,opt):
        opt.zero_grad(set_to_none=True)
        loss=(parameter*torch.rand_like(parameter)).square().sum()
        loss.backward()
        opt.step()
        return {"loss":float(loss.detach()),"sft":float(loss.detach()),"contrast":0.}
    history.append(step(p,optimizer))
    saved=save(tmp_path,torch,{"p":p},optimizer,history,config,"c"*64)
    second=step(p,optimizer)
    expected=p.detach().clone()
    q=torch.nn.Parameter(torch.zeros(2))
    restored=torch.optim.AdamW([q],lr=config["lr"],foreach=False,fused=False)
    actual_history,initial=restore(saved["path"],saved["manifest_sha256"],torch,{"p":q},restored,config)
    assert actual_history==history and initial=="c"*64
    assert step(q,restored)==second
    assert torch.equal(q,expected)
    with pytest.raises(ValueError):
        restore(saved["path"],"0"*64,torch,{"p":q},restored,config)
    with pytest.raises(ValueError):
        restore(saved["path"],saved["manifest_sha256"],torch,{"p":q},restored,{**config,"batch":99})
    from pathlib import Path
    file=Path(saved["path"])/"state.safetensors"
    with file.open("ab") as stream:stream.write(b"corrupt")
    with pytest.raises(ValueError):
        restore(saved["path"],saved["manifest_sha256"],torch,{"p":q},restored,config)


def test_launcher_resume_pins(tmp_path,monkeypatch):
    from super_professeur import sapiens_v3_local_runner as runner
    from types import SimpleNamespace
    monkeypatch.setattr(runner,"preflight",lambda p:{"ready":True})
    def launch(command,**kwargs):
        assert command[-4:]==["--resume","resume-0016","--resume-sha256","a"*64]
        assert kwargs["timeout"]==300
        return SimpleNamespace(returncode=0)
    monkeypatch.setattr(runner.subprocess,"run",launch)
    assert runner.run(tmp_path/"new",5,"cpu",("resume-0016","a"*64))["status"]=="completed"
