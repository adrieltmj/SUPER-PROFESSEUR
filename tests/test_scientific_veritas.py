import pytest
from super_professeur.scientific_tool_registry import execute

def check(tool,**args):
    return execute("veritas."+tool,args)["result"]

def test_dimensions():
    mass={"dimension":[0,1,0,0,0,0,0],"power":1}
    velocity={"dimension":[1,0,-1,0,0,0,0],"power":2}
    assert check("dimensions",terms=[[mass,velocity]],expected=[2,1,-2,0,0,0,0])["consistent"]
    assert not check("dimensions",terms=[[mass],[mass,velocity]],expected=[2,1,-2,0,0,0,0])["consistent"]

def test_conservation():
    assert check("conservation",initial=10,final=12,inputs=5,outputs=3)["balanced"]
    assert not check("conservation",initial=10,final=13,inputs=5,outputs=3)["balanced"]

def test_measurement():
    r=check("measurement",observed=10,predicted=11,observed_std=.3,predicted_std=.4)
    assert r["standardized_discrepancy"]==pytest.approx(2)
    assert r["consistent"]
    assert not check("measurement",observed=10,predicted=12,observed_std=.3,predicted_std=.4)["consistent"]

def test_contradictions():
    a={"id":"a","condition":"same","quantity":"energy","unit":"J","value":10}
    b={**a,"id":"b","value":12}
    assert check("contradictions",predictions=[a,b],absolute_tolerance=1)["status"]=="contradiction_detected"
    assert check("contradictions",predictions=[a,{**b,"condition":"different"}])["status"]=="not_comparable"

def test_replication():
    r=check("replication",predictions=[1,2,3],observations=[1,2,3],absolute_tolerance=.1)
    assert r["consistent"] and not r["independent_replication_verified"]
    assert len(r["prediction_sha256"])==64
    assert not check("replication",predictions=[1,2,3],observations=[1,2,4],absolute_tolerance=.1)["consistent"]

def test_invalid_uncertainty():
    with pytest.raises(ValueError):
        check("measurement",observed=1,predicted=1,observed_std=0,predicted_std=0)
