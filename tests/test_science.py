import pytest
from urllib.parse import urlsplit,parse_qs
from fastapi.testclient import TestClient
from super_professeur.science import Science,Publication,calculate
from super_professeur.crossref import acquire,AcquisitionError
from super_professeur.storage import Store
from super_professeur.auth import Auth
from super_professeur.main import create_app
from super_professeur.config import Settings

@pytest.fixture
def setup(tmp_path):
    store=Store(str(tmp_path/"science.sqlite3"));store.initialize()
    science=Science(store);science.initialize()
    auth=Auth(store,3600)
    ids=[]
    for u in ("student1","student2"):
        auth.register(u,"long-test-password")
        ids.append(auth.resolve(auth.login(u,"long-test-password"))["id"])
    return science,store,*ids

@pytest.mark.parametrize("protocol,inputs,key,expected",[
("constant-acceleration-v1",{"velocity":"2","acceleration":"3","seconds":"4"},"displacement_m","32"),
("kinetic-energy-v1",{"mass":"2","velocity":"3"},"energy_J","9"),
("ohm-law-v1",{"current":"2","resistance":"5"},"voltage_V","10"),
("pendulum-small-angle-squared-v1",{"length":"2","gravity":"10"},"period_squared_over_4pi_squared_s2","1/5")])
def test_calculations(protocol,inputs,key,expected):
    r=calculate(protocol,inputs)
    assert r["results"][key]==expected and not r["physical_validation"] and not r["original_discovery"]

@pytest.mark.parametrize("protocol,inputs",[
("arbitrary",{}),("kinetic-energy-v1",{"mass":"-1","velocity":"1"}),
("constant-acceleration-v1",{"velocity":"1","acceleration":"1","seconds":"-1"}),
("ohm-law-v1",{"current":"1","resistance":"-1"}),
("pendulum-small-angle-squared-v1",{"length":"1","gravity":"0"}),
("kinetic-energy-v1",{"mass":"1","velocity":"10000000000"}),
("kinetic-energy-v1",{"mass":"eval(1)","velocity":"1"}),
("kinetic-energy-v1",{"mass":"1","velocity":"1","extra":"0"})])
def test_rejections(protocol,inputs):
    with pytest.raises(ValueError): calculate(protocol,inputs)

def test_crossref_bounds_and_parse():
    def fake(url):
        parts=urlsplit(url);q=parse_qs(parts.query)
        assert parts.netloc=="api.crossref.org" and q["rows"]==["3"] and q["query.bibliographic"]==["velocity & rows=999"]
        assert "abstract" not in q["select"][0]
        return {"message":{"items":[{"DOI":"10.1234/ABC","title":["Velocity"],"published":{"date-parts":[[2024]]},"type":"journal-article"},{"DOI":"10.1234/abc","title":["Duplicate"]},{"DOI":"invalid","title":["Bad"]}]}}
    r=acquire("velocity & rows=999",3,transport=fake)
    assert len(r)==1 and r[0].doi=="10.1234/abc" and r[0].year==2024
    assert not r[0].record()["scientific_claim_verified"]

@pytest.mark.parametrize("query,rows",[("",1),("x",0),("x",21),("x"*301,2)])
def test_acquisition_limit(query,rows):
    with pytest.raises(ValueError): acquire(query,rows,transport=lambda _:pytest.fail("network called"))

def test_bad_envelope():
    with pytest.raises(AcquisitionError): acquire("science",transport=lambda _:{"message":[]})

def test_ingest_and_search(setup):
    science,_,_,_=setup
    p=Publication("10.1234/test","Velocity in physics",2024)
    science.ingest([p]);science.ingest([p])
    r=science.search("velocity")
    assert len(r)==1 and r[0]["status"]=="metadata_only"

def test_metadata_not_in_teaching(setup):
    from super_professeur.knowledge import Knowledge
    science,store,_,_=setup
    science.ingest([Publication("10.1234/test","Quasarxyzz",2024)])
    k=Knowledge(store);k.initialize()
    assert not k.search("Quasarxyzz")

def test_reproduction_and_ownership(setup):
    s,_,a,b=setup
    r=s.run(a,"kinetic-energy-v1",{"mass":"2","velocity":"3"})
    assert s.get(a,r["id"])==r
    replay=s.reproduce(a,r["id"])
    assert replay["matches"] and not replay["independent_verification"]
    with pytest.raises(LookupError): s.get(b,r["id"])
    with pytest.raises(LookupError): s.propose(b,"Test hypothesis","Method",r["id"])

def test_fractional_reexecution(setup):
    s,_,a,_=setup
    r=s.run(a,"ohm-law-v1",{"current":"0.5","resistance":"2.5"})
    assert s.reproduce(a,r["id"])["matches"]

def test_hypothesis_quarantine(setup):
    s,_,a,b=setup
    p=s.propose(a,"New hypothesis","Test method")
    assert p["status"]=="hypothesis" and not p["eligible_for_teaching_as_fact"]
    assert len(s.proposals(a))==1 and not s.proposals(b)

def test_tampering(setup):
    s,store,a,_=setup
    r=s.run(a,"kinetic-energy-v1",{"mass":"2","velocity":"3"})
    with store.connect() as db:
        db.execute("UPDATE experiments SET sha256='bad' WHERE id=?",(r["id"],))
    with pytest.raises(RuntimeError): s.reproduce(a,r["id"])

def test_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"api.sqlite3")))) as c:
        assert c.get("/v1/science/protocols").status_code==401
        p={"username":"student","password":"long-test-password"}
        c.post("/auth/register",json=p)
        h={"Authorization":"Bearer "+c.post("/auth/login",json=p).json()["access_token"]}
        assert len(c.get("/v1/science/protocols",headers=h).json()["protocols"])==4
        r=c.post("/v1/science/experiments",headers=h,json={"protocol":"kinetic-energy-v1","inputs":{"mass":"2","velocity":"3"}})
        assert r.status_code==201
        ident=r.json()["id"]
        assert c.post("/v1/science/experiments/"+ident+"/reproduce",headers=h,content=b"").json()["matches"]
        assert c.post("/v1/science/proposals",headers=h,json={"question":"Test hypothesis","method":"Test method","experiment_id":ident}).status_code==201
        assert len(c.get("/v1/science/proposals",headers=h).json()["results"])==1
        assert not c.get("/v1/science/publications",params={"q":"physics"},headers=h).json()["results"]
