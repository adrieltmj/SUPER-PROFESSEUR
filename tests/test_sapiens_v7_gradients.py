import math
import os
from pathlib import Path
import pytest
from super_professeur.sapiens_v7_gradients import distribution,validate_update_evidence,measure_delta,analyze

def test_distribution():
    assert distribution([1,2,3])=={"count":3,"minimum":1,"median":2,"maximum":3,"mean":2}
    for x in ([],[float("nan")],[-1],[True]):
        with pytest.raises(ValueError):distribution(x)

def test_update_contract():
    r={"parameter_norm_before":10.,"parameter_delta_norm":.01,"gradient_norm_before":3.,"gradient_norm_after":1.}
    assert validate_update_evidence(r)["relative_update_norm"]==.001
    for k,v in (("parameter_delta_norm",0),("parameter_norm_before",0),("gradient_norm_after",2),("gradient_norm_before",float("inf")),("parameter_delta_norm",True)):
        with pytest.raises(ValueError):validate_update_evidence({**r,k:v})

def test_delta_measurement():
    torch=pytest.importorskip("torch")
    before={"a":torch.tensor([3.,4.])}
    after={"a":torch.tensor([3.,5.])}
    assert measure_delta(torch,before,after)=={"parameter_norm_before":5.,"parameter_delta_norm":1.}
    with pytest.raises(ValueError):measure_delta(torch,before,{"b":after["a"]})
    with pytest.raises(ValueError):measure_delta(torch,before,{"a":torch.tensor([3.,float("nan")])})

def test_real_gradient_archive():
    root=os.environ.get("V7_REAL_ARCHIVES")
    if not root:pytest.skip("Dedicated read-only evidence CI")
    root=Path(root);r=analyze(root/"r2.zip",root/"v3.zip",root/"r1.zip")
    assert r["arms"]["supervised"]["clipped_steps"]==24
    assert r["arms"]["contrastive"]["clipped_steps"]==24
    assert r["arms"]["supervised"]["raw_norm"]["maximum"]==pytest.approx(3.902116060256958)
    assert r["arms"]["contrastive"]["raw_norm"]["maximum"]==pytest.approx(3.9157795906066895)
    assert r["causal_clipping_failure_proven"] is False
    print("V7_GRADIENT_AUDIT_OK")
