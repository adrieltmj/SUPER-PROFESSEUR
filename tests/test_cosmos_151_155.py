import pytest
from super_professeur.cosmos_professional import taylor,conjugate_gradient,mech_thermal,rc_step,stoichiometry
from fastapi.testclient import TestClient
from super_professeur.main import create_app
from super_professeur.config import Settings

def test_taylor():
    r=taylor(["0","0","1"],"1","3",1)
    assert r["shifted_coefficients"]==["1","2","1"]
    assert r["approximation"]=="5" and r["exact_value"]=="9" and r["exact_remainder"]=="4"
    assert taylor(["3"],"1","2",0)["exact_remainder"]=="0"

def test_cg():
    r=conjugate_gradient(["4","4","4"],["-1","-1"],["2","4","10"])
    assert r["converged"]
    assert r["solution"]==pytest.approx([1,2,3])
    assert not conjugate_gradient(["4","4","4"],["-1","-1"],["2","4","10"],max_iterations=1)["converged"]
    with pytest.raises(ValueError):conjugate_gradient(["1","1"],["2"],["1","1"])

def test_mechanical_heat():
    r=mech_thermal("1","4","1","1","0","2","10","300")
    assert r["final_temperature_K"]>300 and r["final_heat_J"]>0
    assert r["final_balance_error_J"]<1e-5
    assert mech_thermal("1","4","0","1","0","2","10","300")["final_temperature_K"]==300

def test_rc():
    import math
    r=rc_step("2","1/2","10","0","1")
    assert r["time_constant_s"]=="1"
    assert r["samples"][-1]["capacitor_voltage_V"]==pytest.approx(10*(1-math.exp(-1)))
    assert r["max_energy_balance_error_J"]<1e-10
    r=rc_step("2","1/2","0","10","1")
    assert r["max_energy_balance_error_J"]<1e-10

def species():
    return [{"id":"A2","atoms":{"A":2},"coefficient":"-1","initial_mol":"2"},
            {"id":"B2","atoms":{"B":2},"coefficient":"-1","initial_mol":"3"},
            {"id":"AB","atoms":{"A":1,"B":1},"coefficient":"2","initial_mol":"0"}]

def test_stoichiometry():
    r=stoichiometry(species())
    assert r["balanced"] and r["extent_mol"]=="2" and r["limiting_reactants"]==["A2"]
    assert r["final_amounts"][-1]["final_mol"]=="4"
    s=species();s[-1]["coefficient"]="1"
    assert not stoichiometry(s)["balanced"]
    assert stoichiometry(s)["extent_mol"] is None

def test_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"db.sqlite")))) as c:
        path="/v3/cosmos/symbolic/taylor"
        body={"coefficients":["0","0","1"],"center":"1","at":"3","order":1}
        assert c.post(path,json=body).status_code==401
        u={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=u).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        r=c.post(path,json=body,headers=h)
        assert r.status_code==200 and r.json()["exact_remainder"]=="4"
        assert c.post("/v3/cosmos/chemistry/stoichiometry",json={"species":species()},headers=h).json()["balanced"]
