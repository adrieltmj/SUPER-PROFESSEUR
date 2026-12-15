import pytest
from super_professeur.veritas_review import Review
from super_professeur.prometheus_documents import Documents
from super_professeur.storage import Store
from super_professeur.auth import Auth

@pytest.fixture
def setup(tmp_path):
    store=Store(str(tmp_path/"review.db"));store.initialize()
    auth=Auth(store,3600)
    ids=[]
    for name in ("reader1","reader2"):
        auth.register(name,"long-test-password")
        ids.append(auth.resolve(auth.login(name,"long-test-password"))["id"])
    docs=Documents(store);docs.initialize()
    review=Review(store);review.initialize()
    refs=[]
    for doi,text in [("10.1234/a","mass = 1 kg"),("10.1234/b","mass = 2 kg")]:
        result=docs.put(ids[0],doi,"Example",text,"CC0-1.0","Author",True)
        refs.append({"doi":doi,"document_sha256":result["sha256"],"start":0,"end":len(text),"role":"supports"})
    return review,docs,ids,refs

def test_review_chain_and_isolation(setup):
    r,d,(a,b),refs=setup
    case=r.create(a,"Candidate claim",refs)
    ident=case["id"]
    assert r.get(a,ident)["status"]=="unreviewed"
    first=r.decide(a,ident,"supported_candidate","Two sources, conditions still uncertain")
    second=r.decide(a,ident,"insufficient_evidence","No independent replication")
    assert second["previous_sha256"]==first["sha256"]
    result=r.get(a,ident)
    assert result["status"]=="insufficient_evidence"
    assert not result["eligible_for_teaching_as_fact"]
    assert not result["source_indicators"]["independence_verified"]
    assert not r.list(b)
    with pytest.raises(LookupError):
        r.get(b,ident)
    with pytest.raises(LookupError):
        r.create(b,"Claim",refs)
    assert not r.delete(b,ident)

def test_conflict_to_review_and_stale(setup):
    r,d,(a,b),refs=setup
    c=d.conflicts(a)["candidates"][0]
    refs=[{k:v for k,v in c[side].items() if k!="excerpt"}|{"role":role} for side,role in [("left","supports"),("right","challenges")]]
    ident=r.create(a,"Check mass under equal conditions",refs)["id"]
    with pytest.raises(ValueError):
        r.decide(a,ident,"supported_candidate","One support only")
    r.decide(a,ident,"contested_candidate","Compare conditions")
    d.delete(a,refs[1]["doi"])
    result=r.get(a,ident)
    assert result["status"]=="stale_evidence"
    assert result["evidence"][1]["document"] is None
    with pytest.raises(ValueError):
        r.decide(a,ident,"insufficient_evidence","Outdated")
    assert r.delete(a,ident)

def test_tampering(setup):
    r,d,(a,b),refs=setup
    ident=r.create(a,"Claim",refs)["id"]
    r.decide(a,ident,"insufficient_evidence","Unknown")
    with r.store.connect() as db:
        db.execute("UPDATE veritas_events SET sha256='bad'")
    with pytest.raises(RuntimeError):
        r.get(a,ident)

def test_bounds(setup):
    r,d,(a,b),refs=setup
    with pytest.raises(ValueError):
        r.create(a,"Claim",[refs[0],refs[0]])
    with pytest.raises(LookupError):
        r.create(a,"Claim",[refs[0]|{"end":1000}])

def test_api(tmp_path):
    from fastapi.testclient import TestClient
    from super_professeur.main import create_app
    from super_professeur.config import Settings
    with TestClient(create_app(Settings(database=str(tmp_path/"api.db")))) as c:
        root="/v3/veritas/reviews"
        assert c.get(root).status_code==401
        p={"username":"student","password":"long-test-password"}
        c.post("/auth/register",json=p)
        h={"Authorization":"Bearer "+c.post("/auth/login",json=p).json()["access_token"]}
        assert c.get(root,headers=h).json()["results"]==[]
        doc={"doi":"10.1234/a","title":"Test","text":"mass = 1 kg","license":"CC0-1.0","attribution":"Author","rights_confirmed":True}
        sha=c.post("/v3/research/documents",json=doc,headers=h).json()["sha256"]
        ref={"doi":doc["doi"],"document_sha256":sha,"start":0,"end":len(doc["text"]),"role":"context"}
        response=c.post(root,json={"claim":"Check conditions","references":[ref]},headers=h)
        assert response.status_code==201
        ident=response.json()["id"]
        assert c.post(root+"/"+ident+"/decisions",json={"decision":"insufficient_evidence","rationale":"No replication"},headers=h).status_code==201
        assert c.get(root+"/"+ident,headers=h).json()["status"]=="insufficient_evidence"
        assert c.delete(root+"/"+ident,headers=h).status_code==200
