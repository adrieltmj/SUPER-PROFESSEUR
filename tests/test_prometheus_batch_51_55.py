import pytest
from super_professeur.storage import Store
from super_professeur.auth import Auth
from super_professeur.prometheus_documents import Documents
from super_professeur.prometheus_memory import Memory
from super_professeur.veritas_review import Review
from super_professeur.prometheus_evolution import conflicts,refresh,teaching_candidate
from super_professeur.prometheus_media import table,annotation

@pytest.fixture
def setup(tmp_path):
    s=Store(str(tmp_path/"db.sqlite"));s.initialize();auth=Auth(s,3600)
    ids=[]
    for name in ("reader1","reader2"):
        auth.register(name,"long-test-password")
        ids.append(auth.resolve(auth.login(name,"long-test-password"))["id"])
    d=Documents(s);d.initialize();m=Memory(s,d);m.initialize();r=Review(s);r.initialize()
    return d,m,r,*ids

def put(d,a,name,text):
    return d.put(a,"10.1234/"+name,name,text,"CC0-1.0","Author",True)

def test_conflicts(setup):
    d,_,_,a,b=setup
    put(d,a,"a","mass = 1 +/- 0.1 kg")
    put(d,a,"b","mass = 1000 ± 100 g")
    assert conflicts(d,a)["candidates"]==[]
    put(d,a,"c","mass = 1500 ± 100 g")
    r=conflicts(d,a)["candidates"][0]
    assert r["normalized_unit"]=="kg" and r["right_interval"]==["7/5","8/5"]
    assert not r["contradiction_verified"]
    assert conflicts(d,b)["candidates"]==[]

def test_memory(setup):
    d,m,_,a,b=setup
    put(d,a,"a","Energy measurement")
    item=m.remember(a,"10.1234/a",0,6,"Energy")
    assert m.list(a)[0]["evidence"]["excerpt"]=="Energy"
    assert m.list(b)==[] and not m.delete(b,item["id"])
    put(d,a,"a","Changed")
    assert m.list(a)[0]["status"]=="stale" and m.list(a)[0]["evidence"] is None
    assert m.delete(a,item["id"])

def test_refresh():
    class Scheduler:
        def __init__(self):self.n=0
        def run_due(self,*,allow_network):
            assert allow_network
            self.n+=1
            return {"status":"success" if self.n==1 else "nothing_due"}
    s=Scheduler()
    with pytest.raises(ValueError):refresh(s)
    assert refresh(s,allow_network=True)["attempts"]==2

def test_media():
    r=table("mass,label\n1,a\n3,b")
    assert r["numeric_columns"][0]["mean"]=="2"
    with pytest.raises(ValueError):table("a,b\n1")
    with pytest.raises(ValueError):annotation("image_description","a"*64,"diagram")
    assert not annotation("image_description","a"*64,"diagram",rights_confirmed=True)["automatic_perception_performed"]

def test_teaching(setup):
    d,_,review,a,b=setup
    refs=[]
    for name in ("a","b"):
        r=put(d,a,name,"Energy")
        refs.append({"doi":r["doi"],"document_sha256":r["sha256"],"start":0,"end":6,"role":"supports"})
    ident=review.create(a,"Candidate",refs)["id"]
    assert teaching_candidate(review,a,ident)["status"]=="withhold"
    review.decide(a,ident,"supported_candidate","Owner review")
    r=teaching_candidate(review,a,ident)
    assert r["status"]=="discussion_candidate" and not r["eligible_for_teaching_as_fact"]
    d.delete(a,refs[0]["doi"])
    assert teaching_candidate(review,a,ident)["status"]=="withhold"
    with pytest.raises(LookupError):teaching_candidate(review,b,ident)

def test_api(tmp_path):
    from fastapi.testclient import TestClient
    from super_professeur.main import create_app
    from super_professeur.config import Settings
    with TestClient(create_app(Settings(database=str(tmp_path/"api.db")))) as c:
        path="/v3/research/evolution/table"
        assert c.post(path,json={"text":"a\n1"}).status_code==401
        u={"username":"student","password":"long-test-password"}
        c.post("/auth/register",json=u)
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        r=c.post(path,json={"text":"a\n1\n3"},headers=h)
        assert r.status_code==200 and r.json()["numeric_columns"][0]["mean"]=="2"
