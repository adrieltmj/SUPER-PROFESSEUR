import pytest
from super_professeur.sapiens_curriculum import digest
from super_professeur.sapiens_v7_exploration import plan
from super_professeur.sapiens_v7_runner import authorize,execute,check_update,TRAINING_ENABLED
from super_professeur.sapiens_v6_objective import scalar_objective
A="a"*64;B="b"*64
def test_locked_before_io(tmp_path):
    assert TRAINING_ENABLED is False
    with pytest.raises(PermissionError):authorize("TRAIN-V7",digest(plan()))
    out=tmp_path/"out"
    with pytest.raises(PermissionError):execute("TRAIN-V7",digest(plan()),None,None,None,None,out)
    assert not out.exists()

def record(entry):
    nll=[1.,1.,1.,1.]
    loss=scalar_objective(entry["batch"],"supervised",nll,[])["total"]
    return {"optimization":{"step":entry["step"],"batch_sha256":digest(entry["batch"]),"rate":entry["rate"],
                "positive_nll":nll,"penalties":[],"loss":loss,"gradient_norm_before":2.,"gradient_norm_after":1.},
            "telemetry":{"parameter_norm_before":10.,"parameter_delta_norm":.01,"gradient_norm_before":2.,"gradient_norm_after":1.},
            "relative_update_norm":.001,"before_sha256":A,"after_sha256":B,"optimizer_generation":0,"optimizer_step":1}
def test_update_continuity():
    e=plan()["entries"][0];r=record(e)
    assert check_update(e,r,A,0,1)==B
    for patch in ({"before_sha256":B},{"after_sha256":A},{"optimizer_generation":1},{"optimizer_step":2},{"relative_update_norm":0.}):
        with pytest.raises(ValueError):check_update(e,{**r,**patch},A,0,1)
    with pytest.raises(ValueError):check_update(e,r,A,1,1)
def test_tampered_telemetry():
    e=plan()["entries"][0];r=record(e)
    r["telemetry"]["gradient_norm_before"]=3.
    with pytest.raises(ValueError):check_update(e,r,A,0,1)
