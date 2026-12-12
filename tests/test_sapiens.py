import pytest
from fastapi.testclient import TestClient
from super_professeur.sapiens import Step,ReasoningError,solve_system,statistics,logic_entailment,execute_plan,decompose
from super_professeur.sapiens_context import Context
from super_professeur.sapiens_benchmark import benchmark
from super_professeur.storage import Store
from super_professeur.knowledge import Knowledge
from super_professeur.auth import Auth
from super_professeur.config import Settings
from super_professeur.main import create_app

@pytest.fixture
def setup(tmp_path):
    s=Store(str(tmp_path/"sapiens.sqlite3"));s.initialize()
    k=Knowledge(s);k.initialize()
    return s,k

@pytest.mark.parametrize("args,kind",[ (("2","1","5","1","-1","1"),"unique"), (("1","2","3","2","4","6"),"infinite"), (("1","2","3","2","4","7"),"none"), (("0","0","1","0","0","0"),"none") ])
def test_system(args,kind):
    r=solve_system(*args);assert r["kind"]==kind and r["verified"]
    if kind=="unique": assert (r["x"],r["y"])==("2","1")

def test_statistics():
    r=statistics(["1","2","3","4"])
    assert r["mean"]=="5/2" and r["median"]=="5/2" and r["population_variance"]=="5/4"

@pytest.mark.parametrize("values",[[],["1"]*101,["NaN"],["1/0"]])
def test_invalid_statistics(values):
    with pytest.raises(ValueError):statistics(values)

def test_logic():
    r=logic_entailment(["P",["implies","P","Q"]],"Q")
    assert r["entailed"] and r["premises_satisfiable"] and r["counterexample"] is None
    r=logic_entailment([["implies","P","Q"],"Q"],"P")
    assert not r["entailed"] and r["counterexample"]=={"P":False,"Q":True}

def test_unsatisfiable_distinguished():
    r=logic_entailment(["P",["not","P"]],"Q")
    assert r["entailed"] and not r["premises_satisfiable"]

@pytest.mark.parametrize("expr",[["exec","P"],["and","P"],["not"],"bad variable",["and","P",3]])
def test_invalid_logic(expr):
    with pytest.raises(ReasoningError):logic_entailment([],expr)

def test_logic_variable_bound():
    with pytest.raises(ReasoningError):logic_entailment([f"P{i}" for i in range(9)],"P0")

def test_dependency_execution(setup):
    _,k=setup
    steps=[Step("b","linear",{"a":"2","b":"0","c":{"$ref":"a.result"}},("a",)),Step("a","arithmetic",{"operation":"add","a":"3","b":"5"})]
    r=execute_plan(steps,k)
    assert r["status"]=="completed" and r["steps"][1]["output"]["solution"]=="4"

def test_blocked_dependency(setup):
    _,k=setup
    r=execute_plan([Step("a","arithmetic",{"operation":"divide","a":"1","b":"0"}),Step("b","linear",{},("a",))],k)
    assert r["status"]=="partial" and r["steps"][1]["output"]["status"]=="blocked"

@pytest.mark.parametrize("steps",[[Step("a","linear",{},("a",))],[Step("a","linear",{},("missing",))],[Step("a","linear",{}),Step("a","linear",{})],[Step("a","shell",{})]])
def test_invalid_plans(setup,steps):
    with pytest.raises(ReasoningError):execute_plan(steps,setup[1])

def test_undeclared_reference(setup):
    r=execute_plan([Step("a","arithmetic",{"operation":"add","a":{"$ref":"b.result"},"b":"1"})],setup[1])
    assert r["steps"][0]["output"]["status"]=="failed"

def test_cross_domain_plan(setup):
    r=execute_plan([Step("physics","science",{"protocol":"kinetic-energy-v1","inputs":{"mass":"2","velocity":"3"}}),Step("math","statistics",{"values":["9","3"]}),Step("docs","retrieve",{"topic":"énergie cinétique"})],setup[1])
    assert r["status"]=="completed" and len(r["steps"])==3

def test_decomposition():
    p=decompose("Construire un système d'exploitation","informatique")
    assert len(p["steps"])==6 and not p["automatically_executable"]

def test_benchmark(setup):
    r=benchmark(setup[1]);assert r["passed"]==r["total"]==8 and not r["live_model_evaluated"]

def test_context_ownership(setup):
    s,_=setup;auth=Auth(s,3600);ids=[]
    for u in ("student1","student2"):
        auth.register(u,"long-test-password")
        ids.append(auth.resolve(auth.login(u,"long-test-password"))["id"])
    c=Context(s);c.initialize();a,b=ids
    r=c.create(a,"variables","informatique")
    with pytest.raises(LookupError):c.get(b,r["id"])
    with pytest.raises(LookupError):c.update(b,r["id"],"autre")
    with pytest.raises(LookupError):c.delete(b,r["id"])
    assert c.update(a,r["id"],"fonctions")["topic"]=="fonctions"
    c.delete(a,r["id"])
    with pytest.raises(LookupError):c.get(a,r["id"])

def test_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"api.sqlite3")))) as c:
        assert c.post("/v1/sapiens/reason",json={"steps":[]}).status_code==401
        p={"username":"student","password":"long-test-password"}
        c.post("/auth/register",json=p)
        h={"Authorization":"Bearer "+c.post("/auth/login",json=p).json()["access_token"]}
        r=c.post("/v1/sapiens/reason",headers=h,json={"steps":[{"id":"a","tool":"arithmetic","inputs":{"operation":"add","a":"1","b":"2"}}]})
        assert r.json()["steps"][0]["output"]["result"]=="3"
        r=c.post("/v1/sapiens/contexts",headers=h,json={"topic":"variables Python","domain":"informatique"})
        ident=r.json()["id"]
        assert c.get("/v1/sapiens/contexts/"+ident+"/teach",headers=h).json()["references"]
        assert c.delete("/v1/sapiens/contexts/"+ident,headers=h).json()["deleted"]
