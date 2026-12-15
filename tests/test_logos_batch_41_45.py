import pytest
from super_professeur.logos_advanced import inverse,interval,correct,causal_sensitivity
from super_professeur.logos_evaluation import run

def test_inverse():
    assert inverse("mass_from_energy",{"energy":"0","velocity":"0"})["status"]=="underdetermined"
    assert inverse("mass_from_energy",{"energy":"1","velocity":"0"})["status"]=="inconsistent"
    assert inverse("series_resistance",{"voltage":"4","power":"4","r1":"5"})["status"]=="inconsistent"
    r=inverse("missing_group_mean",{"n1":"2","n2":"3","mean1":"1","overall":"4"})
    assert r["answer"]=="6" and r["substitution_verified"]

def test_uncertainty():
    r=interval("series_power",{"r1":["1","2"],"r2":["1","2"],"voltage":["-2","3"]})
    assert r["minimum"]=="0" and r["maximum"]=="9/2"
    assert not r["probability_or_confidence_interval"]
    with pytest.raises(ValueError):interval("kinetic_energy",{"mass":["0","2"],"velocity":["1","2"]})

def test_correct():
    r=correct("kinetic_energy",{"mass":"2","velocity":"3"},{"answer":"9","unit":"W"})
    assert r["issues"]==["unit_mismatch"] and r["verified_answer"]=="9"
    assert not r["model_weights_updated"]

def test_regression():
    r=run()
    assert r["total"]==r["passed"]==85
    assert not r["independent_benchmark"]

def test_api(tmp_path):
    from fastapi.testclient import TestClient
    from super_professeur.main import create_app
    from super_professeur.config import Settings
    with TestClient(create_app(Settings(database=str(tmp_path/"api.db")))) as c:
        p="/v3/logos/inverse";data={"goal":"mass_from_energy","inputs":{"energy":"9","velocity":"3"}}
        assert c.post(p,json=data).status_code==401
        user={"username":"student","password":"long-test-password"}
        c.post("/auth/register",json=user)
        h={"Authorization":"Bearer "+c.post("/auth/login",json=user).json()["access_token"]}
        r=c.post(p,json=data,headers=h)
        assert r.status_code==200 and r.json()["answer"]=="2"
