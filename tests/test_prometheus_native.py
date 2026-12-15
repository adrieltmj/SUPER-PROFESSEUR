import pytest
from super_professeur.prometheus_native import acquire,NativeIndex,record
from super_professeur.crossref import AcquisitionError
from super_professeur.prometheus_extract import extract
from super_professeur.prometheus_documents import Documents
from super_professeur.storage import Store
from super_professeur.auth import Auth

def test_arxiv_native():
    atom=b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>http://arxiv.org/abs/2401.12345v2</id><title>Quantum test</title><published>2024-01-01</published></entry></feed>'
    r=acquire("arxiv","quantum",1,xml_transport=lambda _:atom)
    assert r[0]["identifier"]=="2401.12345v2" and r[0]["year"]==2024

@pytest.mark.parametrize("raw",[b'<!DOCTYPE x [<!ENTITY a "bad">]><x/>',b'<bad/>',b'\xff',b'x'*262145])
def test_bad_atom(raw):
    with pytest.raises(AcquisitionError):
        acquire("arxiv","physics",xml_transport=lambda _:raw)

def test_pubmed_native():
    def fake(url):
        if "esearch.fcgi" in url:
            return {"esearchresult":{"idlist":["12345"]}}
        assert "id=12345" in url
        return {"result":{"12345":{"uid":"12345","title":"Biology","pubdate":"2020 May"}}}
    r=acquire("pubmed","biology",1,json_transport=fake)
    assert r[0]["identifier"]=="12345" and r[0]["year"]==2020

def test_bad_ids():
    with pytest.raises(AcquisitionError):
        acquire("pubmed","test",json_transport=lambda _:{"esearchresult":{"idlist":["12&db=other"]}})

def test_native_index(tmp_path):
    store=Store(str(tmp_path/"native.db"));store.initialize()
    n=NativeIndex(store);n.initialize()
    r=record("arxiv","2401.12345","Quantum dynamics",2024)
    n.ingest([r]);n.ingest([r])
    assert len(n.search("quantum"))==1
    assert n.search("quantum",provider="pubmed")==[]
    with store.connect() as db:
        db.execute("UPDATE research_native SET sha256='bad'")
    with pytest.raises(RuntimeError):
        n.search("quantum")

def test_extract_exact():
    text="Energy energy motion.\nE = m*c^2\nThe expression $x^2$ is a candidate."
    r=extract(text)
    assert r["concept_candidates"][0]["term"]=="energy"
    assert {x["excerpt"] for x in r["equation_candidates"]}=={"E = m*c^2","$x^2$"}
    for x in r["equation_candidates"]+r["concept_candidates"]:
        assert text[x["start"]:x["end"]]==x["excerpt"]
    assert not r["scientific_claim_verified"]

def test_analysis_private(tmp_path):
    store=Store(str(tmp_path/"private.db"));store.initialize()
    auth=Auth(store,3600)
    users=[]
    for name in ("reader1","reader2"):
        auth.register(name,"long-test-password")
        users.append(auth.resolve(auth.login(name,"long-test-password"))["id"])
    d=Documents(store);d.initialize()
    d.put(users[0],"10.1234/abc","Test","Energy energy\nE = m*c^2","CC0-1.0","Author",True)
    assert d.analyze(users[0],"10.1234/abc")["equation_candidates"]
    with pytest.raises(LookupError):
        d.analyze(users[1],"10.1234/abc")
