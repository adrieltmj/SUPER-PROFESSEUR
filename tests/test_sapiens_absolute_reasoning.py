import pytest
from super_professeur.sapiens_absolute_reasoning import solve
from super_professeur.science import digest

def test_electric_lift():
    facts={"mass":"10","height":"5","gravity":"10","efficiency":"1/2","voltage":"20","current":"5"}
    r=solve("electric_lift",facts)
    assert r["answers"]["duration"]["value"]=="10"
    assert r["answers"]["input_energy"]["value"]=="1000"
    assert r["answers"]["duration"]["dimension"]==[0,0,1,0]
    assert r["report_sha256"]==digest({k:v for k,v in r.items() if k!="report_sha256"})
    assert not r["empirical_validation"]
    assert solve("electric_lift",facts,r["answers"])["candidate_review"]["status"]=="accepted"
    bad=dict(r["answers"]);bad["duration"]={"value":"10","dimension":[1,0,0,0]}
    assert solve("electric_lift",facts,bad)["candidate_review"]["incorrect_quantities"]==["duration"]
    with pytest.raises(ValueError):solve("electric_lift",facts|{"efficiency":"2"})
    with pytest.raises(ValueError):solve("electric_lift",facts|{"unknown":"1"})

def test_pump_and_battery():
    r=solve("water_pump",{"density":"1000","volume":"2","height":"10","gravity":"10","efficiency":"1/2","power":"1000"})
    assert r["answers"]["duration"]["value"]=="400"
    assert r["answers"]["flow"]["value"]=="1/200"
    assert r["answers"]["mass"]["value"]=="2000"
    b=solve("battery_resistor",{"voltage":"12","resistance":"6","energy":"2400","efficiency":"1/2"})
    assert b["answers"]["duration"]["value"]=="50"
    assert b["answers"]["current"]["value"]=="2"
    assert b["answers"]["power"]["value"]=="24"
    with pytest.raises(ValueError):solve("battery_resistor",{"voltage":"12","resistance":"0","energy":"2400","efficiency":"1/2"})

def test_authenticated_route():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from super_professeur.sapiens_api import build_sapiens_router
    from fastapi import HTTPException
    app=FastAPI()
    def user():raise HTTPException(401,"Unauthorized")
    app.include_router(build_sapiens_router(None,None,user,lambda *args:None))
    client=TestClient(app)
    payload={"model":"battery_resistor","facts":{"voltage":"12","resistance":"6","energy":"2400","efficiency":"1/2"}}
    assert client.post("/v1/sapiens/absolute/reason",json=payload).status_code==401
    app.dependency_overrides[user]=lambda:{"id":"test"}
    r=client.post("/v1/sapiens/absolute/reason",json=payload)
    assert r.status_code==200
    assert r.json()["answers"]["duration"]["value"]=="50"
    assert client.post("/v1/sapiens/absolute/reason",json=payload|{"facts":{}}).status_code==422
