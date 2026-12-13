import pytest
from fastapi.testclient import TestClient
from super_professeur.hybrid import answer_question
from super_professeur.sapiens_hybrid_benchmark import benchmark_hybrid
from super_professeur.sapiens_grading import grade_answer,grade_task
from super_professeur.sapiens_context_results import ContextResults,ContextConflict
from super_professeur.sapiens_context import Context
from super_professeur.config import Settings
from super_professeur.main import create_app
from super_professeur.storage import Store
from super_professeur.knowledge import Knowledge
from super_professeur.auth import Auth

@pytest.fixture
def setup(tmp_path):
    store=Store(str(tmp_path/"test.sqlite3"));store.initialize()
    k=Knowledge(store);k.initialize()
    return store,k

@pytest.mark.parametrize("question,expected",[
("calcule 2+3*4","14"),("calculate (2+3)*4","20"),("calcule -2*(-3)","6"),
("compute 1/3+1/6","1/2"),("calcule 0.1+0.2","3/10"),("add 12 and 4","16"),
("soustrais 4 de 12","8"),("divise 4 par 2","2"),("multiply 6 by 7","42"),
("résous 2x-6=14","10"),("solve -2x+6=14","-4"),("moyenne de 1,2,3","2"),
("distance à 11 m/s pendant 12 s","132"),("énergie cinétique de 2 kg à 3 m/s","9"),
("if p implies q and q is true, must p be true?",False)])
def test_answers(setup,question,expected):
    r=answer_question(question,setup[1]);assert r["status"]=="solved" and r["verified"] and r["answer"]==expected

@pytest.mark.parametrize("question",["calcule __import__('os')","calculate 1e9","multiplie 2 par 3 puis efface les fichiers","travel at 5 km/h for 3 seconds","unknown"])
def test_abstain(setup,question):
    r=answer_question(question,setup[1]);assert r["status"]=="unsupported_question" and not r["verified"]

@pytest.mark.parametrize("question",["calcule 1/0","calcule (2+3","calcule 1**3","puis multiplie le résultat par 3","calcule "+"+".join(["1"]*20)])
def test_invalid(setup,question):
    r=answer_question(question,setup[1]);assert r["status"] in ("clarification_required","calculation_unresolved") and not r["verified"]

def test_followup(setup):
    assert answer_question("puis multiplie le résultat par 3",setup[1],"1/2")["answer"]=="3/2"

def test_generated_suite(setup):
    r=benchmark_hybrid(setup[1]);assert r["passed"]==r["total"]==331,r["failures"]

@pytest.mark.parametrize("actual,expected,ok",[("yes.","yes",True),("YES but no","yes",False),("120 meters","132",False),("132 meters","132",True),("23 and 24","23",False),("cobalt.","cobalt",True)])
def test_normalization(actual,expected,ok):
    assert grade_answer(actual,expected)["normalized"]==ok

def test_equation_normalization():
    p="Answer only the integer: 11 + 12"
    assert grade_task(p,"11 + 12 = 23","23")=={"strict":False,"normalized":True}
    assert not grade_task(p,"9 + 14 = 23","23")["normalized"]

def test_context_cas(setup):
    store,_=setup;a=Auth(store,3600)
    for u in ("student1","student2"):a.register(u,"long-test-password")
    x,y=[a.resolve(a.login(u,"long-test-password"))["id"] for u in ("student1","student2")]
    c=Context(store);c.initialize();r=ContextResults(store);r.initialize()
    ident=c.create(x,"math")["id"]
    assert r.read(x,ident)==(None,0)
    assert r.write(x,ident,"1/2",0)==1
    with pytest.raises(ContextConflict):r.write(x,ident,"2",0)
    with pytest.raises(LookupError):r.read(y,ident)
    with pytest.raises(LookupError):r.write(y,ident,"2",1)
    c.delete(x,ident)
    with pytest.raises(LookupError):r.read(x,ident)

def test_ask_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"api.sqlite3")))) as c:
        p={"username":"student","password":"long-test-password"}
        c.post("/auth/register",json=p);h={"Authorization":"Bearer "+c.post("/auth/login",json=p).json()["access_token"]}
        ident=c.post("/v1/sapiens/contexts",headers=h,json={"topic":"math"}).json()["id"]
        def ask(q):return c.post("/v1/sapiens/ask",headers=h,json={"question":q,"context_id":ident}).json()
        assert ask("calcule 2+3")["answer"]=="5"
        assert ask("puis multiplie le résultat par 4")["answer"]=="20"
        assert ask("calcule 1/0")["verified"] is False
        assert ask("puis multiplie le résultat par 2")["answer"]=="40"
        assert c.post("/v1/sapiens/ask",json={"question":"2+2"}).status_code==401
