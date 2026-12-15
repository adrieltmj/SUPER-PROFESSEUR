import pytest
from super_professeur.cosmos_compute import system,minimize_quadratic,uncertainty

def test_system():
    r=system([["2","1"],["1","3"]],["5","5"])
    assert r["particular_solution"]==["2","1"]
    assert r["determinant"]=="5"
    assert r["rank"]==2
    r=system([["0","2"],["3","0"]],["4","9"])
    assert r["determinant"]=="-6"
    assert r["particular_solution"]==["3","2"]

def test_singular():
    a=[["1","2"],["2","4"]]
    r=system(a,["3","6"])
    assert r["status"]=="infinite"
    assert r["nullspace_basis"]==[["-2","1"]]
    assert system(a,["3","7"])["status"]=="none"

def test_optimum():
    r=minimize_quadratic(["2","4","2"],["-4","-8","2"],["0","0","0"],["1","4","5"])
    assert r["solution"]==["1","2","0"]
    assert r["global_minimum_verified"]
    assert r["gradient"]==["-2","0","2"]
    with pytest.raises(ValueError):minimize_quadratic(["0"],["1"],["0"],["1"])

def test_monte_carlo():
    r=uncertainty("kinetic_energy","2","2","3","3",128,42)
    assert r["mean"]==9 and r["standard_deviation"]==0
    assert r["analytic_mean"]=="9"
    r=uncertainty("product","1","3","2","4",20000,42)
    assert r["analytic_mean"]=="6"
    assert abs(r["mean"]-6)<0.1
    assert r==uncertainty("product","1","3","2","4",20000,42)
    assert r["quantiles"]["p025"]<=r["quantiles"]["p50"]<=r["quantiles"]["p975"]
    assert not r["physical_validation"]

def test_bounds():
    with pytest.raises(ValueError):system([["1","2"]],["1"])
    with pytest.raises(ValueError):uncertainty("sum","0","1","0","1",20001)
    with pytest.raises(ValueError):uncertainty("kinetic_energy","-1","1","0","1")
    with pytest.raises(ValueError):system([["1/0"]],["1"])

def test_api(tmp_path):
    from fastapi.testclient import TestClient
    from super_professeur.main import create_app
    from super_professeur.config import Settings
    with TestClient(create_app(Settings(database=str(tmp_path/"api.db")))) as c:
        p={"matrix":[["2"]],"vector":["4"]}
        path="/v3/cosmos/linear-system"
        assert c.post(path,json=p).status_code==401
        user={"username":"student","password":"long-test-password"}
        c.post("/auth/register",json=user)
        h={"Authorization":"Bearer "+c.post("/auth/login",json=user).json()["access_token"]}
        assert c.post(path,json=p,headers=h).json()["particular_solution"]==["2"]
        assert c.post(path,json={"matrix":[["1","2"]],"vector":["1"]},headers=h).status_code==422
