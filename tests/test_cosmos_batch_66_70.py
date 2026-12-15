import pytest
from super_professeur.cosmos_sparse import solve
from super_professeur.cosmos_calculus import interpolate,calculus
from super_professeur.cosmos_laboratory import damped_oscillator,thermal,resistor_network

def test_sparse():
    n=4096
    r=solve(["-1"]*(n-1),["4"]*n,["-1"]*(n-1),["3"]+["2"]*(n-2)+["3"])
    assert max(abs(x-1) for x in r["solution"])<1e-12
    assert r["relative_backward_error"]<1e-12
    with pytest.raises(ValueError):solve(["1"],["1","1"],["1"],["1","1"])

def test_calculus():
    r=interpolate([{"x":"0","y":"1"},{"x":"1","y":"4"},{"x":"2","y":"9"}])
    assert r["coefficients"]==["1","2","1"]
    r=calculus(r["coefficients"],"0","2","1")
    assert r["derivative"]==["2","2"] and r["definite_integral"]=="26/3" and r["derivative_at"]=="4"

def test_mechanics():
    r=damped_oscillator("1","4","1","1","0","2",256)
    assert r["energy_balance_relative_error"]<1e-6
    assert r["samples"][-1]["mechanical_energy"]<r["samples"][0]["mechanical_energy"]
    t=thermal("10","2","350","300","5")
    assert t["time_constant_s"]==5 and 300<t["samples"][-1]["temperature_K"]<350

def test_circuit():
    branches=[{"a":0,"b":1,"resistance":"2"},{"a":1,"b":2,"resistance":"4"}]
    fixed=[{"node":0,"voltage":"12"},{"node":2,"voltage":"0"}]
    r=resistor_network(3,branches,fixed)
    assert r["node_voltages_V"]==["12","8","0"]
    assert r["total_dissipated_power_W"]=="24" and r["power_balance_verified"]
    with pytest.raises(ValueError):resistor_network(4,branches,fixed)


def test_api(tmp_path):
    from fastapi.testclient import TestClient
    from super_professeur.main import create_app
    from super_professeur.config import Settings
    with TestClient(create_app(Settings(database=str(tmp_path/"api.db")))) as c:
        path="/v3/cosmos/calculus"
        data={"coefficients":["0","0","1"],"lower":"0","upper":"3","at":"2"}
        assert c.post(path,json=data).status_code==401
        u={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=u).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        r=c.post(path,json=data,headers=h)
        assert r.status_code==200 and r.json()["definite_integral"]=="9"
