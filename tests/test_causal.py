import pytest
from super_professeur.sapiens_causal import CausalModel,compare,CausalError
from fastapi.testclient import TestClient
from super_professeur.main import create_app
from super_professeur.config import Settings

def test_confounding():
    r=compare({"U":"1/2"},{"X":"U","Y":"U"},"Y","X")
    assert r["observational_difference"]=="1"
    assert r["average_causal_effect"]=="0"
    assert not r["empirical_causality_verified"]

def test_causal_effect():
    r=compare({"U":"1/4"},{"X":"U","Y":"X"},"Y","X")
    assert r["average_causal_effect"]=="1"

def test_counterfactual():
    m=CausalModel({"U":"1/2"},{"X":"U","Y":["xor","X","U"]})
    assert m.query("Y",{"X":True},{"X":False},mode="counterfactual")["probability"]=="1"
    assert m.query("Y",{"X":True},{"X":False})["status"]=="impossible_evidence"

def test_exact_weight():
    m=CausalModel({"U":"1/3","V":"1/4"},{"Y":["and","U","V"]})
    assert m.query("Y")["probability"]=="1/12"

def test_deterministic_noise():
    m=CausalModel({"U":"0"},{"X":"U"})
    assert m.query("X")["probability"]=="0"
    assert m.query("X",{"X":True})["probability"] is None

@pytest.mark.parametrize("noise,equations",[
({"U":"1/2"},{"X":"Y","Y":"X"}),
({"U":"2"},{"X":"U"}),
({"U":"1/2"},{"X":"missing"}),
({"U":"1/2"},{"U":True}),
({"U":"1/2"},{"X":["exec","U"]}),
({"U":"1/2"},{"X":1}),
({"U":"1/2"},{"X":["and","U"]})])
def test_bad_model(noise,equations):
    with pytest.raises(ValueError):CausalModel(noise,equations)

def test_invalid_assignment():
    m=CausalModel({"U":"1/2"},{"X":"U"})
    for value in ({"X":1},{"U":True},{"missing":True}):
        with pytest.raises(CausalError):m.query("X",intervene=value)

def test_causal_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"api.sqlite3")))) as c:
        body={"noise":{"U":"1/2"},"equations":{"X":"U","Y":"U"},"outcome":"Y","treatment":"X"}
        path="/v1/sapiens/causal/compare"
        assert c.post(path,json=body).status_code==401
        p={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=p).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=p).json()["access_token"]}
        assert c.post(path,headers=h,json=body).json()["average_causal_effect"]=="0"
        body["equations"]={"X":"Y","Y":"X"}
        assert c.post(path,headers=h,json=body).status_code==422


def test_competing_hypotheses():
    from super_professeur.sapiens_causal import compare_hypotheses
    hypotheses=[
        {"name":"common_cause","noise":{"U":"1/2"},"equations":{"X":"U","Y":"U"}},
        {"name":"direct_effect","noise":{"U":"1/2"},"equations":{"X":"U","Y":"X"}}]
    r=compare_hypotheses(hypotheses,"Y","X")
    assert r["comparisons"][0]["same_observed_pair_distribution"]
    assert r["comparisons"][0]["distinguishing_interventions"]==[{"X":False},{"X":True}]
    assert r["selected_hypothesis"] is None and not r["empirical_causality_verified"]
    assert [h["average_causal_effect"] for h in r["hypotheses"]]==["0","1"]

def test_competing_models_reject_duplicate():
    from super_professeur.sapiens_causal import compare_hypotheses
    h={"name":"same","noise":{"U":"1/2"},"equations":{"X":"U","Y":"X"}}
    with pytest.raises(CausalError):compare_hypotheses([h,h],"Y","X")
