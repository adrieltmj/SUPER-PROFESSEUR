import pytest
from super_professeur.genesis_invention import recurrence,counterexample
from super_professeur.genesis_cooling import compare
from fastapi.testclient import TestClient
from super_professeur.main import create_app
from super_professeur.config import Settings

def test_recurrence():
    r=recurrence(["1","3","7","15"],["31","63"])
    assert r["candidates"][0]["heldout_matches"]
    r=recurrence(["0","1","8","27","64"],["125","216"])
    assert any(x["family"]=="polynomial_difference_3" and x["heldout_matches"] for x in r["candidates"])
    assert not r["general_law_proved"]

def test_counterexample():
    r=counterexample(["0","1","2"],["0","1"],"3")
    assert r["counterexample"]=={"x":"3","original":"3","alternative":"9"}
    with pytest.raises(ValueError):counterexample(["0","1"],["0"],"1")

def test_cooling():
    train=[{"step":0,"temperature":"100"},{"step":1,"temperature":"60"},{"step":2,"temperature":"40"}]
    val=[{"step":3,"temperature":"30"},{"step":4,"temperature":"25"}]
    r=compare(train,val,"20",["1/4","1/2"],[5,6],tolerance="0")
    m=r["models"][0]
    assert m["family"]=="exponential_discrete" and m["rate"]=="1/2" and m["validation_mse"]=="0"
    assert r["selected_experiment"] is None
    r=compare(train,val,"20",["1/4","1/2"],[5,6],tolerance="30")
    assert len(r["experiment_candidates"])==2 and not r["physical_validation"]
    with pytest.raises(ValueError):compare(train,val,"20",["1/2"],[3])

def test_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"db.sqlite")))) as c:
        path="/v3/genesis/invention/counterexample"
        body={"sample_x":["0","1","2"],"coefficients":["0","1"],"test_x":"3"}
        assert c.post(path,json=body).status_code==401
        u={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=u).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        r=c.post(path,json=body,headers=h)
        assert r.status_code==200 and r.json()["finite_data_uniqueness_refuted"]
