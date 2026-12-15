import pytest
from super_professeur.storage import Store
from super_professeur.auth import Auth
from super_professeur.science import Publication
from super_professeur.prometheus import LiteratureIndex
from super_professeur.prometheus_native import NativeIndex,record
from super_professeur.prometheus_documents import Documents
from super_professeur.prometheus_federation import search,discover
from super_professeur.prometheus_publications import sections,citations
from super_professeur.prometheus_neural_index import search as neural_search

@pytest.fixture
def setup(tmp_path):
    s=Store(str(tmp_path/"db.sqlite"));s.initialize();auth=Auth(s,3600)
    ids=[]
    for name in ("reader1","reader2"):
        auth.register(name,"long-test-password");ids.append(auth.resolve(auth.login(name,"long-test-password"))["id"])
    i=LiteratureIndex(s);i.initialize();n=NativeIndex(s);n.initialize();d=Documents(s);d.initialize()
    return i,n,d,*ids

def test_federation(setup):
    i,n,*_=setup
    def fake(p,q,rows):
        if p=="crossref":return [Publication("10.1234/a","Energy motion"),Publication("10.1234/b","Energy motion")]
        return [record("pubmed","123","Energy motion")]
    with pytest.raises(ValueError):discover(i,n,"energy",["crossref"],acquirer=fake)
    r=discover(i,n,"energy",["crossref","pubmed"],allow_network=True,acquirer=fake)
    assert r["acquisition_attempts"]==3
    assert len(search(i,n,"energy")["results"])==3
    assert not r["scientific_claim_verified"]

def test_sections_graph(setup):
    _,_,d,a,b=setup
    text="Methods\nWe measured energy.\nResults\nSee 10.1234/b.\nLimitations\nSmall sample."
    d.put(a,"10.1234/a","Energy",text,"CC0-1.0","Author",True)
    d.put(a,"10.1234/b","Second","Other text","CC0-1.0","Author",True)
    result=sections(d,a,"10.1234/a")
    assert {x["section"] for x in result["sections"]}=={"methods","results","limitations"}
    assert all(x["excerpt"]==text[x["start"]:x["end"]] for x in result["sections"])
    r=citations(d,a);assert r["edges"][0]["to"]=="10.1234/b"
    assert not r["edges"][0]["citation_verified"]
    assert not citations(d,b)["edges"]
    with pytest.raises(LookupError):sections(d,b,"10.1234/a")

def test_neural_scope(setup):
    _,_,d,a,b=setup
    d.put(a,"10.1234/a","Energy","energy motion","CC0-1.0","Author",True)
    d.put(a,"10.1234/b","Other","cell biology","CC0-1.0","Author",True)
    def fake(texts):return [[1,0] if "energy" in s else [0,1] for s in texts]
    r=neural_search(d,a,"energy",fake)
    assert r["results"][0]["doi"]=="10.1234/a" and r["results"][0]["cosine"]==1
    assert neural_search(d,b,"energy",fake)["results"]==[]
    with pytest.raises(ValueError):neural_search(d,a,"energy",lambda x:[[0,0]])

def test_api(tmp_path):
    from fastapi.testclient import TestClient
    from super_professeur.main import create_app
    from super_professeur.config import Settings
    with TestClient(create_app(Settings(database=str(tmp_path/"api.db")))) as c:
        p="/v3/literature/federated/search"
        assert c.get(p,params={"q":"energy"}).status_code==401
        u={"username":"student","password":"long-test-password"}
        c.post("/auth/register",json=u)
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        assert c.get(p,params={"q":"energy"},headers=h).json()["results"]==[]
