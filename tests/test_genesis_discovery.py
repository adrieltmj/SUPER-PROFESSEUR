import pytest
from super_professeur.genesis_discovery import explore,reproduce

def obs(xs,f):
    return [{"x":str(x),"y":str(f(x))} for x in xs]

def test_quadratic():
    f=lambda x:2*x*x+3*x+1
    a=explore(obs([0,2,4,6],f),obs([1,3,5],f))
    assert a["preferred_candidate_degree"]==2
    assert a["hypotheses"][2]["coefficients"]==["1","3","2"]
    assert a["hypotheses"][2]["validation_mse"]=="0"
    assert a["proposed_measurements"]
    assert not a["scientific_claim_verified"]
    assert not a["independent_test_performed"]
    assert reproduce(a)["matches"]
    a["preferred_candidate_degree"]=0
    assert not reproduce(a)["matches"]

def test_tie():
    a=explore(obs([0,2,4],lambda x:5),obs([1,3],lambda x:5))
    assert a["lowest_validation_error_degrees"]==[0,1,2]
    assert a["preferred_candidate_degree"]==0
    assert a["proposed_measurements"]==[]

def test_anomaly_and_split():
    t=obs([0,2,4],lambda x:x)
    v=obs([1,3],lambda x:x+1)
    a=explore(t,v,"1/2")
    assert all(r["exceeds_tolerance"] for r in a["hypotheses"][1]["residuals"])
    with pytest.raises(ValueError):explore(t,obs([0,3],lambda x:x))
    with pytest.raises(ValueError):explore(t,v,"-1")
    with pytest.raises(ValueError):explore(t+t,v)

def test_api(tmp_path):
    from fastapi.testclient import TestClient
    from super_professeur.main import create_app
    from super_professeur.config import Settings
    with TestClient(create_app(Settings(database=str(tmp_path/"api.db")))) as c:
        payload={"training":obs([0,2,4],lambda x:x),"validation":obs([1,3],lambda x:x)}
        endpoint="/v3/genesis/explore"
        assert c.post(endpoint,json=payload).status_code==401
        user={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=user).status_code==201
        headers={"Authorization":"Bearer "+c.post("/auth/login",json=user).json()["access_token"]}
        r=c.post(endpoint,json=payload,headers=headers)
        assert r.status_code==200
        assert r.json()["preferred_candidate_degree"]==1
