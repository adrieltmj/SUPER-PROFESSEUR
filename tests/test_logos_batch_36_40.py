import asyncio
import pytest
from super_professeur.logos_reasoning import solve,plan
from super_professeur.logos_hybrid import answer
from super_professeur.logos_proofs import division,verify
from super_professeur.contracts import ModelResponse

@pytest.mark.parametrize("goal,inputs,expected",[
    ("kinetic_energy",{"mass":"2","velocity":"-3"},"9"),
    ("series_power",{"r1":"2","r2":"4","voltage":"12"},"24"),
    ("weighted_mean",{"n1":"2","n2":"3","mean1":"1","mean2":"4"},"14/5"),
    ("linear_equation",{"a":"2","b":"3","c":"9"},"3")])
def test_solve(goal,inputs,expected):
    r=solve(goal,inputs)
    assert r["answer"]==expected and r["formula_cross_check_passed"]
    assert r["execution"]["status"]=="completed"
    assert not r["external_physical_validation"]

def test_invalid():
    with pytest.raises(ValueError):plan("series_power",{"r1":"0","r2":"1","voltage":"2"})
    with pytest.raises(ValueError):plan("shell",{})
    with pytest.raises(ValueError):plan("weighted_mean",{"n1":"1/2","n2":"1","mean1":"1","mean2":"2"})

def test_hybrid():
    class Provider:
        async def generate(self,request):return ModelResponse('{"answer":"999","unit":"J"}',"fake")
    r=asyncio.run(answer("kinetic_energy",{"mass":"2","velocity":"3"},Provider(),allow_model=True))
    assert r["candidate_status"]=="rejected_mismatch" and r["verified_result"]["answer"]=="9"
    assert asyncio.run(answer("kinetic_energy",{"mass":"2","velocity":"3"}))["candidate_status"]=="disabled"

def test_proof():
    r=division(["-1","0","1"],["-1","1"])
    assert r["quotient"]==["1","1"] and r["remainder"]==["0"] and r["verified"]
    assert verify(r["dividend"],r["divisor"],r["quotient"],r["remainder"])["verified"]
    assert not verify(r["dividend"],r["divisor"],["2","1"],["0"])["verified"]
    r=division(["1","2"],["1","0","1"])
    assert r["quotient"]==["0"] and r["remainder"]==["1","2"]
    with pytest.raises(ValueError):division(["1"],["0"])

def test_api(tmp_path):
    from fastapi.testclient import TestClient
    from super_professeur.main import create_app
    from super_professeur.config import Settings
    with TestClient(create_app(Settings(database=str(tmp_path/"api.db")))) as c:
        p="/v3/logos/solve";data={"goal":"linear_equation","inputs":{"a":"2","b":"3","c":"9"}}
        assert c.post(p,json=data).status_code==401
        user={"username":"student","password":"long-test-password"}
        c.post("/auth/register",json=user)
        h={"Authorization":"Bearer "+c.post("/auth/login",json=user).json()["access_token"]}
        r=c.post(p,json=data,headers=h)
        assert r.status_code==200 and r.json()["verified_result"]["answer"]=="3"
