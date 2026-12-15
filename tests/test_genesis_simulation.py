import math
import pytest
from super_professeur.genesis_simulation import simulate,stability

@pytest.mark.parametrize("model,initial",[("decay","1"),("oscillator","1"),("logistic","1/4")])
def test_rk4(model,initial):
    r=simulate(model,"1",initial,"2",32)
    assert r["fine"]["max_absolute_error"]<r["coarse"]["max_absolute_error"]
    assert r["fine"]["max_absolute_error"]<1e-5
    assert not r["refinement"]["convergence_proven"]
    assert not r["physical_validation"]
    assert r["report_sha256"]==simulate(model,"1",initial,"2",32)["report_sha256"]
    assert len(r["coarse"]["samples"])==33

def test_decay_sensitivity():
    r=simulate("decay","1","1","2",128)
    assert abs(r["fine"]["final_state"][0]-math.exp(-2))<1e-8
    assert abs(r["sensitivity"]["central_difference"][0]+2*math.exp(-2))<1e-4

def test_oscillator_stability():
    assert not stability("oscillator",1,0.1,"euler")["nonamplifying"]
    assert stability("oscillator",1,0.1,"rk4")["nonamplifying"]
    e=simulate("oscillator","1","1","2",32,"euler")
    r=simulate("oscillator","1","1","2",32,"rk4")
    assert e["coarse"]["energy_drift_max"]>r["coarse"]["energy_drift_max"]

def test_bounds():
    for args in [("bad","1","1","2"),("decay","0","1","2"),("logistic","1","1","2"),("decay","10","1","20")]:
        with pytest.raises(ValueError):simulate(*args)
    with pytest.raises(ValueError):simulate("decay","1","1","2",True)
    with pytest.raises(ValueError):simulate("decay","1","1","2",2049)

def test_api(tmp_path):
    from fastapi.testclient import TestClient
    from super_professeur.main import create_app
    from super_professeur.config import Settings
    with TestClient(create_app(Settings(database=str(tmp_path/"api.db")))) as c:
        path="/v3/genesis/simulate"
        p={"model":"decay","rate":"1","initial":"1","duration":"2"}
        assert c.post(path,json=p).status_code==401
        user={"username":"student","password":"long-test-password"}
        c.post("/auth/register",json=user)
        h={"Authorization":"Bearer "+c.post("/auth/login",json=user).json()["access_token"]}
        assert c.post(path,json=p,headers=h).status_code==200
        assert c.post(path,json={**p,"steps":True},headers=h).status_code==422
