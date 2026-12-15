import pytest
from super_professeur.genesis_design import design,register,compare,reproduction
from fastapi.testclient import TestClient
from super_professeur.main import create_app
from super_professeur.config import Settings

def inputs():
    return {"area":"1","delta_t":"20","max_heat":"10","max_thickness":"1/5","max_cost":"30",
            "materials":[{"id":"a","conductivity":"1/10","thickness":"1/10","cost_per_m2":"5"},
                         {"id":"b","conductivity":"1/20","thickness":"1/10","cost_per_m2":"12"}]}

def test_design():
    r=design(**inputs())
    assert r["evaluated_candidates"]==5
    assert r["selected"]["layers"]==["a","a"]
    assert r["selected"]["heat_W"]=="10"
    assert r["selected"]["cost"]=="10"
    assert any(x["layers"]==["b"] for x in r["pareto_front"])
    assert design(**(inputs()|{"max_heat":"1"}))["selected"] is None

def test_reproduction():
    d=design(**inputs());reg=register(d,["10","30"],"1")
    assert reg["predictions_W"]==["5","15"]
    obs=[{"delta_t":"30","heat_W":"16"},{"delta_t":"10","heat_W":"5"}]
    r=compare(reg,obs)
    assert r["status"]=="not_refuted_by_supplied_measurements"
    assert r["mean_squared_error_W2"]=="1/2"
    p=reproduction(reg,r,["5","15"],"External reviewer")
    assert p["external_predictions_match"] and not p["independent_method_verified"]
    assert not p["eligible_for_teaching_as_discovery"]
    assert not reproduction(reg,r,["5","16"],"Reviewer")["external_predictions_match"]
    with pytest.raises(ValueError):compare(reg|{"tolerance":"100"},obs)
    with pytest.raises(ValueError):reproduction(reg,r|{"status":"forged"},["5","15"],"Reviewer")
    assert compare(reg,[obs[0]|{"heat_W":"18"},obs[1]])["status"]=="fails_declared_tolerance"

def test_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"db.sqlite")))) as c:
        path="/v3/genesis/invention/layers"
        assert c.post(path,json=inputs()).status_code==401
        u={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=u).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        r=c.post(path,json=inputs(),headers=h)
        assert r.status_code==200 and r.json()["selected"]["layers"]==["a","a"]
        r=c.post(path+"/register",json={"design_report":r.json(),"temperature_differences":["10","30"]},headers=h)
        assert r.status_code==200 and r.json()["predictions_W"]==["5","15"]
