import pytest
from super_professeur.prometheus_graph import graph,conflict_candidates
from super_professeur.prometheus_documents import Documents,passages
from super_professeur.storage import Store
from super_professeur.auth import Auth

def fixture_records():
    return {"10.1234/a":({"text":"Energy and mass.\nvelocity = 10 m"},"a"),
            "10.1234/b":({"text":"Énergie et masse.\nvelocity = 20 m"},"b")}

def test_graph_traceability():
    records=fixture_records()
    result=graph(records,passages,"energy")
    edge=next(e for e in result["edges"] if {e["left"],e["right"]}=={"energy","mass"})
    assert edge["document_count"]==2
    for item in edge["evidence"]:
        data,checksum=records[item["doi"]]
        assert item["excerpt"]==data["text"][item["start"]:item["end"]]
        assert item["document_sha256"]==checksum
    assert not result["causality_verified"]
    assert len(graph(records,passages,limit=1)["edges"])==1
    assert graph(records,passages,"botany")["edges"]==[]

def test_candidates_not_verdicts():
    result=conflict_candidates(fixture_records())
    r=result["candidates"][0]
    assert r["label"]=="velocity" and r["left_value"]=="10" and r["right_value"]=="20"
    assert not r["contradiction_verified"]
    assert r["status"]=="requires_context_review"

def test_equal_and_different_unit():
    a={"text":"mass = 1 kg"}
    for text in ["mass = 1.0 kg","mass = 1 g","other = 2 kg"]:
        assert conflict_candidates({"a":(a,"a"),"b":({"text":text},"b")})["candidates"]==[]

def test_private_graph_and_deletion(tmp_path):
    store=Store(str(tmp_path/"graph.db"));store.initialize()
    auth=Auth(store,3600)
    ids=[]
    for name in ("reader1","reader2"):
        auth.register(name,"long-test-password")
        ids.append(auth.resolve(auth.login(name,"long-test-password"))["id"])
    docs=Documents(store);docs.initialize()
    for owner,doi,text in [(ids[0],"10.1234/a","Energy mass\nmass = 1 kg"),(ids[0],"10.1234/b","Energy mass\nmass = 2 kg"),(ids[1],"10.1234/c","Energy mass\nmass = 3 kg")]:
        docs.put(owner,doi,"Test",text,"CC0-1.0","Author",True)
    assert len(docs.conflicts(ids[0])["candidates"])==1
    assert docs.conflicts(ids[1])["candidates"]==[]
    assert all("10.1234/c" not in e["documents"] for e in docs.graph(ids[0])["edges"])
    docs.delete(ids[0],"10.1234/b")
    assert docs.conflicts(ids[0])["candidates"]==[]
    with store.connect() as db:
        db.execute("UPDATE research_docs_v3 SET checksum='bad' WHERE owner=?",(ids[0],))
    with pytest.raises(RuntimeError):
        docs.graph(ids[0])

def test_authenticated_routes(tmp_path):
    from fastapi.testclient import TestClient
    from super_professeur.main import create_app
    from super_professeur.config import Settings
    with TestClient(create_app(Settings(database=str(tmp_path/"api.db")))) as c:
        root="/v3/research/documents"
        for endpoint in ("/graph","/conflicts"):
            assert c.get(root+endpoint).status_code==401
        user={"username":"student","password":"long-test-password"}
        c.post("/auth/register",json=user)
        h={"Authorization":"Bearer "+c.post("/auth/login",json=user).json()["access_token"]}
        assert c.get(root+"/graph",headers=h).json()["edges"]==[]
        assert c.get(root+"/conflicts",headers=h).json()["candidates"]==[]
