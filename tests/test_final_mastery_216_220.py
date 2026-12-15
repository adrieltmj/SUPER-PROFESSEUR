import pytest
from super_professeur.logos_ultimate import composite,affine,classify
from super_professeur.config import Settings
from super_professeur.main import create_app
from fastapi.testclient import TestClient

def test_composite():
    r=composite({"mass":"20","height":"5","gravity":"10","efficiency":"1/2","duration":"10"},{"energy_j":"1000","power_w":"200"})
    assert r["answers"]=={"energy_j":"2000","power_w":"200"}
    assert r["critique"]["incorrect_quantities"]==["energy_j"] and r["methods_agree"]
    r=composite({"density":"1000","volume":"1/10","height":"2","gravity":"10","efficiency":"1/2","duration":"20"})
    assert r["answers"]=={"energy_j":"4000","power_w":"200"}
    assert composite({"voltage":"12","resistance":"6","duration":"10"})["answers"]=={"energy_j":"240","power_w":"24"}
    assert composite({"mass":"1"})["status"]=="abstained"
    with pytest.raises(ValueError):composite({"voltage":"12","resistance":"0","duration":"1"})

def eq(rhs,**coefficients):return {"coefficients":coefficients,"rhs":rhs}

def test_affine():
    e=[eq("3",x="1",y="1"),eq("1",x="1",y="-1")]
    r=affine(["x","y","z"],e,"x")
    assert r["answer"]=="2" and r["certificate"]["coefficients"]=={"x":"1","y":"0","z":"0"}
    r=affine(["x","y"],[e[0]],"x")
    assert r["status"]=="underdetermined" and r["countermodels"][0]["x"]!=r["countermodels"][1]["x"]
    r=affine(["x","y"],[e[0],eq("4",x="1",y="1")],"x")
    assert r["status"]=="inconsistent" and r["certificate"]["rhs"]!="0"
    assert all(v=="0" for v in r["certificate"]["coefficients"].values())

def test_logic():
    assert classify(["A",["implies","A","B"]],"B")["status"]=="entailed"
    assert classify([["not","A"]],"A")["status"]=="refuted"
    r=classify(["A"],"B")
    assert r["status"]=="undetermined" and r["supporting_model"]["B"] and not r["counterexample"]["B"]
    assert classify(["A",["not","A"]],"B")["status"]=="inconsistent_premises"

def test_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"db.sqlite")))) as c:
        root="/v3/logos/ultimate";body={"facts":{"voltage":"12","resistance":"6","duration":"10"}}
        assert c.post(root+"/composite",json=body).status_code==401
        u={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=u).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        assert c.post(root+"/composite",json=body,headers=h).json()["answers"]["energy_j"]=="240"
        assert c.post(root+"/affine",json={"variables":["x"],"equations":[eq("4",x="2")],"goal":"x"},headers=h).json()["answer"]=="2"
        assert c.post(root+"/claim",json={"premises":["A"],"conclusion":"B"},headers=h).json()["status"]=="undetermined"
