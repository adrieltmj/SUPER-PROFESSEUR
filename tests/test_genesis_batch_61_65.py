import pytest
from super_professeur.genesis_replication import register,compare,optimize,reproduce,independent_check
from super_professeur.genesis_engineering import insulation

def points(xs):return [{"x":str(x),"y":str(2*x)} for x in xs]

@pytest.fixture
def reg():return register(points([1,2,3]),points([4,5]),["6","7","8"])

def test_preregister(reg):
    r=compare(reg,points([6,7,8]))
    p=next(m for m in r["comparisons"] if m["family"]=="proportional")
    assert p["status"]=="not_refuted_by_supplied_observations"
    assert any(m["status"]=="fails_declared_tolerance" for m in r["comparisons"])
    assert reproduce(reg,r)["matches"]
    r["scientific_claim_verified"]=True
    assert not reproduce(reg,r)["matches"]
    reg["tolerance"]="1"
    with pytest.raises(ValueError):compare(reg,points([6,7,8]))

def test_optimization(reg):
    r=optimize(reg,["1","2","3"],"2")
    assert r["optimal_for_declared_finite_grid"]
    assert r["distinguished_pairs"]>0
    assert r["selected_x"]==["6"]
    assert optimize(reg,["3","4","5"],"2")["selected_x"]==[]
    with pytest.raises(ValueError):optimize(reg,["0","1","2"],"2")

def test_engineering():
    rows=[{"id":"a","conductivity":"1/10","thickness":"1/10","cost_per_m2":"2"},
          {"id":"b","conductivity":"1/10","thickness":"1/5","cost_per_m2":"3"}]
    r=insulation("10","20","100","40",rows)
    assert r["selected"]=="b"
    assert r["candidates"][1]["heat_loss_W"]=="100"
    assert not r["construction_or_safety_certified"]
    assert insulation("10","20","100","20",rows)["selected"] is None

def test_independent(reg):
    p={m["family"]:m["predictions"][:] for m in reg["models"]}
    r=independent_check(reg,points([6,7,8]),p,"declared external reviewer")
    assert r["all_predictions_match"] and not r["independent_method_verified"]
    p["proportional"][0]="99"
    assert not independent_check(reg,points([6,7,8]),p,"reviewer")["all_predictions_match"]

def test_api(tmp_path):
    from fastapi.testclient import TestClient
    from super_professeur.main import create_app
    from super_professeur.config import Settings
    with TestClient(create_app(Settings(database=str(tmp_path/"api.db")))) as c:
        path="/v3/genesis/preregister"
        data={"training":points([1,2,3]),"validation":points([4,5]),"test_x":["6","7"]}
        assert c.post(path,json=data).status_code==401
        u={"username":"student","password":"long-test-password"}
        c.post("/auth/register",json=u)
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        r=c.post(path,json=data,headers=h)
        assert r.status_code==200 and r.json()["test_x"]==["6","7"]
