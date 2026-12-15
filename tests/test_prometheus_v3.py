import pytest
from urllib.parse import urlsplit,parse_qs
from super_professeur.prometheus import acquire,LiteratureIndex
from super_professeur.prometheus_documents import Documents,passages
from super_professeur.science import Publication
from super_professeur.storage import Store
from super_professeur.auth import Auth

def test_openalex():
    def fake(url):
        assert urlsplit(url).netloc=="api.openalex.org"
        assert parse_qs(urlsplit(url).query)["per_page"]==["2"]
        return {"results":[{"doi":"https://doi.org/10.1234/ABC","display_name":"Physics","publication_year":2024,"type":"article"},{"doi":None}]}
    assert acquire("openalex","physics",2,transport=fake)==[Publication("10.1234/abc","Physics",2024,"article")]

def test_zenodo():
    def fake(url):
        assert urlsplit(url).netloc=="zenodo.org"
        assert parse_qs(urlsplit(url).query)["size"]==["1"]
        return {"hits":{"hits":[{"doi":"10.1234/abc","metadata":{"title":"Data","publication_date":"2024-03-01","resource_type":{"type":"dataset"}}}]}}
    assert acquire("zenodo","data",1,transport=fake)==[Publication("10.1234/abc","Data",2024,"dataset")]

@pytest.fixture
def setup(tmp_path):
    store=Store(str(tmp_path/"docs.db"));store.initialize()
    auth=Auth(store,3600)
    ids=[]
    for name in ("reader1","reader2"):
        auth.register(name,"long-test-password")
        ids.append(auth.resolve(auth.login(name,"long-test-password"))["id"])
    docs=Documents(store);docs.initialize()
    return docs,*ids

def test_private_passages(setup):
    docs,a,b=setup
    text="Énergie cinétique. "+("other words "*100)
    args=(a,"10.1234/abc","Physics",text,"CC-BY-4.0","Author",True)
    docs.put(*args)
    match=docs.search(a,"energie")[0]
    assert match["excerpt"]==text[match["start"]:match["end"]]
    assert not match["scientific_claim_verified"]
    assert not docs.search(b,"energie")
    assert not docs.delete(b,args[1])
    assert docs.delete(a,args[1])
    assert not docs.search(a,"energie")

def test_rights_and_limits(setup):
    docs,a,_=setup
    for text,license,confirmed in [("text","unknown",True),("text","CC0-1.0",False),("x"*20001,"CC0-1.0",True)]:
        with pytest.raises(ValueError):
            docs.put(a,"10.1234/abc","Physics",text,license,"Author",confirmed)

def test_integrity(setup):
    docs,a,_=setup
    docs.put(a,"10.1234/abc","Physics","energy","CC0-1.0","Author",True)
    with docs.store.connect() as db:
        db.execute("UPDATE research_docs_v3 SET checksum='bad'")
    with pytest.raises(RuntimeError):
        docs.search(a,"energy")

def test_new_provider_index(setup):
    docs,_,_=setup
    index=LiteratureIndex(docs.store);index.initialize()
    index.ingest("zenodo",[Publication("10.1234/abc","Energy")])
    assert index.search("energy",provider="zenodo")[0]["sources"][0]["provider"]=="zenodo"

def test_api(tmp_path):
    from fastapi.testclient import TestClient
    from super_professeur.main import create_app
    from super_professeur.config import Settings
    with TestClient(create_app(Settings(database=str(tmp_path/"api.db")))) as c:
        path="/v3/research/documents"
        assert c.get(path+"/search",params={"q":"energy"}).status_code==401
        p={"username":"student","password":"long-test-password"}
        c.post("/auth/register",json=p)
        h={"Authorization":"Bearer "+c.post("/auth/login",json=p).json()["access_token"]}
        doc={"doi":"10.1234/abc","title":"Energy","text":"Energy and motion","license":"CC0-1.0","attribution":"Author","rights_confirmed":True}
        assert c.post(path,json=doc,headers=h).status_code==201
        assert c.get(path+"/search",params={"q":"energy"},headers=h).json()["results"][0]["excerpt"]=="Energy and motion"
        assert c.delete(path,params={"doi":doc["doi"]},headers=h).status_code==200
