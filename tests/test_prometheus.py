import pytest
from urllib.parse import urlsplit,parse_qs
from super_professeur.prometheus import acquire,LiteratureIndex
from super_professeur.crossref import AcquisitionError
from super_professeur.science import Publication
from super_professeur.storage import Store
from super_professeur.knowledge import Knowledge

@pytest.fixture
def index(tmp_path):
    store=Store(str(tmp_path/"literature.db"))
    store.initialize()
    index=LiteratureIndex(store)
    index.initialize()
    return index

def test_europepmc():
    def fake(url):
        assert urlsplit(url).netloc=="www.ebi.ac.uk"
        params=parse_qs(urlsplit(url).query)
        assert params["query"]==["physics & format=xml"]
        assert params["resultType"]==["lite"]
        return {"resultList":{"result":[{"doi":"10.1234/ABC","title":"Physique","pubYear":"2024"},{"title":"Missing DOI"}]}}
    result=acquire("europepmc","physics & format=xml",2,transport=fake)
    assert result==[Publication("10.1234/abc","Physique",2024,"article")]

def test_datacite():
    def fake(url):
        assert urlsplit(url).netloc=="api.datacite.org"
        assert parse_qs(urlsplit(url).query)["page[size]"]==["2"]
        return {"data":[{"attributes":{"doi":"10.1234/abc","titles":[{"title":"Dataset"}],"publicationYear":2025,"types":{"resourceTypeGeneral":"Dataset"}}}]}
    assert acquire("datacite","physics",2,transport=fake)==[Publication("10.1234/abc","Dataset",2025,"Dataset")]

def test_crossref_adapter():
    result=acquire("crossref","physics",1,transport=lambda _:{"message":{"items":[{"DOI":"10.1234/abc","title":["Physics"]}]}})
    assert len(result)==1

@pytest.mark.parametrize("provider,query,rows",[("bad","a",1),("datacite","",1),("europepmc","a",21),("crossref","x"*301,1)])
def test_limits(provider,query,rows):
    with pytest.raises(ValueError):
        acquire(provider,query,rows,transport=lambda _:pytest.fail("unexpected network"))

def test_invalid_envelope():
    with pytest.raises(AcquisitionError):
        acquire("datacite","physics",transport=lambda _:{"data":{}})

def test_index_provenance_and_updates(index):
    p=Publication("10.1234/abc","Énergie cinétique",2024)
    index.ingest("crossref",[p])
    index.ingest("europepmc",[p])
    index.ingest("crossref",[p])
    result=index.search("energie cinetique")
    assert len(result)==1 and result[0]["score"]==2
    assert {s["provider"] for s in result[0]["sources"]}=={"crossref","europepmc"}
    assert not result[0]["scientific_claim_verified"]
    assert len(index.search("energie",provider="crossref")[0]["sources"])==1
    index.ingest("crossref",[Publication(p.doi,"Optique",2024)])
    assert not index.search("energie",provider="crossref")
    assert index.search("optique")
    assert index.search("energie")
    assert not index.search("x' OR 1=1 --")

def test_integrity_and_teaching_separation(index):
    index.ingest("datacite",[Publication("10.1234/abc","Rarexyzzy")])
    knowledge=Knowledge(index.store)
    knowledge.initialize()
    assert not knowledge.search("Rarexyzzy")
    with index.store.connect() as db:
        db.execute("UPDATE literature_v2 SET sha256='bad'")
    with pytest.raises(RuntimeError):
        index.search("Rarexyzzy")

def test_authenticated_search(tmp_path):
    from fastapi.testclient import TestClient
    from super_professeur.main import create_app
    from super_professeur.config import Settings
    with TestClient(create_app(Settings(database=str(tmp_path/"api.db")))) as c:
        assert c.get("/v2/literature/search",params={"q":"physics"}).status_code==401
        p={"username":"student","password":"long-test-password"}
        c.post("/auth/register",json=p)
        h={"Authorization":"Bearer "+c.post("/auth/login",json=p).json()["access_token"]}
        assert c.get("/v2/literature/search",params={"q":"physics"},headers=h).json()["results"]==[]
