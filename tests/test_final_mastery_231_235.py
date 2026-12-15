import pytest
from fastapi.testclient import TestClient
from super_professeur.genesis_creator import hypotheses,register,compare,reproduce,enclosure
from super_professeur.main import create_app
from super_professeur.config import Settings

def p(x,z,y):return {"x":str(x),"z":str(z),"y":str(y)}
TRAIN=[p(0,0,1),p(0,2,1),p(2,0,1),p(2,2,5)]
VALID=[p("1/2","1/2","5/4"),p(2,1,3)]
GRID=[{"x":"1","z":"1"},{"x":"0","z":"1"}]
MEASURED=[p(1,1,2),p(0,1,1)]
def test_hypotheses():
    r=hypotheses(TRAIN,VALID)
    assert r["interaction_coefficient"]=="1" and r["preferred_candidate"]=="bilinear"
    assert r["models"][0]["coefficients"]==["1","0","0","1"]
    assert not r["scientific_novelty_verified"]
    with pytest.raises(ValueError):hypotheses(TRAIN,TRAIN[:2])

def test_prospective():
    r=register(TRAIN,VALID,GRID)
    c=compare(r,MEASURED)
    assert {x["family"]:x["status"] for x in c["comparisons"]}=={"additive":"not_refuted","bilinear":"not_refuted"}
    assert reproduce(r,MEASURED,c["report_sha256"])["same_implementation_reproduced"]
    with pytest.raises(ValueError):compare(r|{"tolerance":"1"},MEASURED)
    with pytest.raises(ValueError):register(TRAIN,VALID,[{"x":"0","z":"0"},{"x":"1","z":"1"}])
    with pytest.raises(ValueError):reproduce(r,MEASURED,"0"*64)

def test_enclosure():
    r=enclosure(["1","2","3"],"8","3","2","24","48")
    assert r["enumerated_candidates"]==10
    assert r["selected"]["dimensions_m"]==["2","2","2"]
    assert r["selected"]["surface_m2"]=="24" and r["selected"]["cost"]=="48"
    assert not r["structural_safety_certified"]
    assert enclosure(["1"],"2","3","1","24","48")["selected"] is None

def test_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"db.sqlite")))) as c:
        root="/v3/genesis/creator";data={"training":TRAIN,"validation":VALID,"test_points":GRID}
        assert c.post(root+"/register",json=data).status_code==401
        u={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=u).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        r=c.post(root+"/register",json=data,headers=h);assert r.status_code==200
        rr=c.post(root+"/compare",json={"registration":r.json(),"measured":MEASURED},headers=h)
        assert rr.status_code==200
        assert c.post(root+"/reproduce",json={"registration":r.json(),"measured":MEASURED,"expected_sha256":rr.json()["report_sha256"]},headers=h).status_code==200
