from dataclasses import replace
import pytest
from fastapi.testclient import TestClient
from super_professeur.config import Settings
from super_professeur.main import create_app
from super_professeur.storage import Store
from super_professeur.knowledge import Document,Knowledge,SEEDS
from super_professeur.intelligence import teach,research
from super_professeur.practice import Practice,PracticeError
from super_professeur.auth import Auth

@pytest.fixture
def store(tmp_path):
    s=Store(str(tmp_path/"core.sqlite3"));s.initialize();return s

@pytest.fixture
def knowledge(store):
    k=Knowledge(store);k.initialize();return k

def test_seed_idempotence(knowledge):
    knowledge.initialize()
    assert len(knowledge.latest())==len(SEEDS)==110

def test_retrieval(knowledge):
    results=knowledge.search("équations linéaires")
    assert results[0].id=="math-equations"
    assert len(results[0].digest)==64

def test_abstention(knowledge):
    assert teach(knowledge,"xyzzy nonsense")["status"]=="insufficient_evidence"

def test_teach_cites(knowledge):
    result=teach(knowledge,"variables Python")
    assert result["status"]=="curated_reference"
    assert {e["citation"] for e in result["explanations"]}<={r["id"] for r in result["references"]}
    assert result["mastery"]=="not_yet_verified"

def test_unreviewed_excluded(knowledge):
    doc=Document("novel","Quasar unique","physics","Quasar unique speculation","https://example.org")
    knowledge.add([doc])
    assert knowledge.search("quasar")==[]
    r=research(knowledge,"quasar")
    assert r["references"][0]["status"]=="unreviewed" and not r["discovery"]

def test_revision_and_rejection(knowledge):
    doc=SEEDS[0]
    updated=replace(doc,revision=2,status="rejected")
    knowledge.add([updated]);knowledge.add([updated])
    assert not any(d.id==doc.id for d in knowledge.search("variables Python",teaching=False))
    with pytest.raises(ValueError):
        knowledge.add([replace(updated,revision=4)])

def test_atomic_import(knowledge):
    d=Document("first","First","test","Body","https://example.org")
    with pytest.raises(ValueError):
        knowledge.add([d,replace(d,id="second",revision=3)])
    assert all(x.id!="first" for x in knowledge.latest())

@pytest.mark.parametrize("url",["http://example.org","file:///etc/passwd","https://user:secret@example.org"])
def test_invalid_source(url):
    with pytest.raises(ValueError):
        Document("source","Source","test","Body",url)

def test_curator_required():
    with pytest.raises(ValueError):
        Document("source","Source","test","Body","https://example.org","curated_reference")

def test_tamper_detected(knowledge,store):
    with store.connect() as db:
        db.execute("UPDATE knowledge SET digest='bad' WHERE id=?",(SEEDS[0].id,))
    with pytest.raises(RuntimeError):
        knowledge.latest()

def users(store):
    auth=Auth(store,3600)
    for u in ("student1","student2"):
        auth.register(u,"long-test-password")
    return [auth.resolve(auth.login(u,"long-test-password"))["id"] for u in ("student1","student2")]

def answer(store,ident):
    with store.connect() as db:
        return db.execute("SELECT answer FROM practice WHERE id=?",(ident,)).fetchone()[0]

def test_practice_isolation_and_replay(store):
    a,b=users(store);p=Practice(store);p.initialize()
    task=p.issue(a,"math-equations")
    assert "answer" not in task
    with pytest.raises(PracticeError):
        p.submit(b,task["id"],"1")
    assert p.submit(a,task["id"],answer(store,task["id"]))["correct"]
    with pytest.raises(PracticeError):
        p.submit(a,task["id"],"1")
    assert all(x["attempts"]==0 for x in p.profile(b))

def test_practice_expiry(store):
    a,_=users(store);now=[100];p=Practice(store,clock=lambda:now[0]);p.initialize()
    task=p.issue(a,"physics-speed");now[0]=1000
    with pytest.raises(PracticeError):
        p.submit(a,task["id"],"2")

def test_retention_requires_time(store):
    a,_=users(store);now=[100];p=Practice(store,clock=lambda:now[0]);p.initialize()
    # Deterministic fixtures for distinct correct responses, independent of RNG.
    with store.connect() as db:
        for i in range(3):
            db.execute("INSERT INTO practice VALUES(?,?,?,?,?,?,?,?,?)",(str(i),a,"math-equations",f"q{i}","1",100,1000,100,1))
    assert p.profile(a)[1]["signal"]=="practice_needed"
    now[0]=86500
    with store.connect() as db:
        db.execute("UPDATE practice SET used_at=? WHERE id='2'",(now[0],))
    assert p.profile(a)[1]["signal"]=="retention_evidence"

def test_routes(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"api.sqlite3")))) as c:
        assert c.get("/v1/profile").status_code==401
        credentials={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=credentials).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=credentials).json()["access_token"]}
        assert c.get("/v1/knowledge/search",params={"q":"vitesse"},headers=h).json()["results"]
        assert c.post("/v1/tutor",json={"topic":"vitesse"},headers=h).json()["references"]
        assert c.post("/v1/research/plan",json={"topic":"vitesse"},headers=h).json()["internet_access"] is False
        task=c.post("/v1/practice",json={"skill":"math-equations"},headers=h).json()
        assert c.post("/v1/practice/"+task["id"]+"/submit",json={"response":"NaN"},headers=h).json()["correct"] is False
        assert c.get("/v1/profile",headers=h).json()["profile"][1]["attempts"]==1
