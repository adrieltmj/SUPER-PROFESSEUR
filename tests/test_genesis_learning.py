from fractions import Fraction
import pytest
from fastapi.testclient import TestClient
from super_professeur.genesis_learning import ResearchPractice,ResearchPracticeError,generate,assess,MAX_ACTIVE
from super_professeur.storage import Store
from super_professeur.auth import Auth
from super_professeur.main import create_app
from super_professeur.config import Settings

@pytest.fixture
def setup(tmp_path):
    store=Store(str(tmp_path/"practice.sqlite3"));store.initialize()
    auth=Auth(store,3600)
    ids=[]
    for name in ("learner_a","learner_b"):
        auth.register(name,"long-test-password")
        ids.append(auth.resolve(auth.login(name,"long-test-password"))["id"])
    clock=[1000]
    practice=ResearchPractice(store,clock=lambda:clock[0],draw=lambda n:0)
    practice.initialize()
    return practice,store,clock,*ids

def test_full_cycle_without_answer_leak(setup):
    p,_,_,a,_=setup
    issue=p.issue(a);ident=issue["id"]
    assert "answers" not in issue and "correction" not in issue
    assert issue["question"]["stage"]=="induction"
    first=p.submit(a,ident,1,{"a":"2","b":"1","prediction":"11"})
    assert first["feedback"]["correct"] and first["next_question"]["stage"]=="refutation"
    second=p.submit(a,ident,2,{"x":"1/2","value":"-3/4"})
    assert second["feedback"]["correct"] and second["next_question"]["stage"]=="transfer"
    third=p.submit(a,ident,3,{"a":"3","b":"1","prediction":"22","compatible":True})
    assert third["completed"] and third["feedback"]["correct"]
    assert not third["mastery_verified"] and not third["unaided_work_verified"]
    assert p.progress(a,ident)["stages_completed"]==3
    assert all(v["correct"] for v in third["practice_evidence"])

def test_replay_order_and_ownership(setup):
    p,_,_,a,b=setup;ident=p.issue(a)["id"]
    with pytest.raises(LookupError):p.progress(b,ident)
    with pytest.raises(LookupError):p.submit(b,ident,1,{"a":"2","b":"1","prediction":"11"})
    with pytest.raises(ResearchPracticeError):p.submit(a,ident,2,{"x":"0","value":"-1"})
    p.submit(a,ident,1,{"a":"2","b":"1","prediction":"11"})
    with pytest.raises(ResearchPracticeError):p.submit(a,ident,1,{"a":"2","b":"1","prediction":"11"})

def test_wrong_answer_retained_and_invalid_not_consumed(setup):
    p,_,_,a,_=setup;ident=p.issue(a)["id"]
    with pytest.raises(ResearchPracticeError):p.submit(a,ident,1,{"a":"bad","b":"1","prediction":"11"})
    assert p.progress(a,ident)["stages_completed"]==0
    r=p.submit(a,ident,1,{"a":"9","b":"1","prediction":"11"})
    assert not r["feedback"]["correct"] and not r["practice_evidence"][0]["correct"]
    assert r["feedback"]["correction"]["a"]=="2"
    assert r["next_stage"]==2

def test_expiry_and_active_limit(setup):
    p,_,clock,a,b=setup
    ids=[p.issue(a)["id"] for _ in range(MAX_ACTIVE)]
    with pytest.raises(ResearchPracticeError):p.issue(a)
    assert p.issue(b)["id"]
    clock[0]+=3600
    with pytest.raises(ResearchPracticeError):p.submit(a,ids[0],1,{"a":"2","b":"1","prediction":"11"})
    assert p.progress(a,ids[0])["expired"]
    assert p.issue(a)["id"]

def test_tampering(setup):
    p,store,_,a,_=setup;ident=p.issue(a)["id"]
    with store.connect() as db:db.execute("UPDATE genesis_practice SET results_sha256='bad' WHERE id=?",(ident,))
    with pytest.raises(RuntimeError,match="integrity"):p.progress(a,ident)

def test_refutation_requires_admissible_correct_witness():
    t=generate(lambda n:0)
    assert assess(t,1,{"x":"0","value":"-1"})["correct"]
    assert not assess(t,1,{"x":"0","value":"-2"})["correct"]
    assert not assess(t,1,{"x":"1","value":"0"})["correct"]
    assert not assess(t,1,{"x":"5","value":"24"})["correct"]

def test_transfer_compatibility_is_boolean():
    t=generate(lambda n:n-1)
    a=t["answers"][2]
    assert a["compatible"] is False
    assert assess(t,2,a)["correct"]
    with pytest.raises(ResearchPracticeError):assess(t,2,{**a,"compatible":"false"})
    assert t["answers"][0]["a"]!=a["a"]

def test_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"api.sqlite3")))) as c:
        path="/v1/science/research-practice"
        assert c.post(path).status_code==401
        p={"username":"researcher","password":"long-test-password"}
        assert c.post("/auth/register",json=p).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=p).json()["access_token"]}
        r=c.post(path,headers=h)
        assert r.status_code==201
        body=r.json();ident=body["id"]
        obs=body["question"]["observations"]
        b=Fraction(obs[0]["y"]);a=Fraction(obs[1]["y"])-b
        response={"stage":1,"response":{"a":str(a),"b":str(b),"prediction":str(5*a+b)}}
        r=c.post(path+"/"+ident+"/attempt",headers=h,json=response)
        assert r.status_code==200 and r.json()["feedback"]["correct"]
        assert c.post(path+"/"+ident+"/attempt",headers=h,json=response).status_code==422
        assert c.get(path+"/"+ident,headers=h).json()["stages_completed"]==1

def test_resume_only_current_question_and_owner(setup):
    p,_,clock,a,b=setup
    ident=p.issue(a)["id"]
    assert p.active(b)["sessions"]==[]
    assert p.active(a)["sessions"][0]["id"]==ident
    first=p.progress(a,ident)
    assert first["next_stage"]==1 and first["next_question"]["stage"]=="induction"
    assert "answers" not in first and "correction" not in first
    p.submit(a,ident,1,{"a":"2","b":"1","prediction":"11"})
    next_stage=p.progress(a,ident)
    assert next_stage["next_stage"]==2 and next_stage["next_question"]["stage"]=="refutation"
    assert p.active(a)["sessions"][0]["stages_completed"]==1
    clock[0]+=3600
    assert p.active(a)["sessions"]==[]
    assert p.progress(a,ident)["next_question"] is None

def test_resume_api_authenticated(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"resume.sqlite3")))) as c:
        path="/v1/science/research-practice"
        assert c.get(path).status_code==401
        auth={"username":"resume_test","password":"long-test-password"}
        assert c.post("/auth/register",json=auth).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=auth).json()["access_token"]}
        ident=c.post(path,headers=h,json={}).json()["id"]
        assert c.get(path,headers=h).json()["sessions"][0]["id"]==ident
        r=c.get(path+"/"+ident,headers=h).json()
        assert r["next_question"]["stage"]=="induction"
        assert "answers" not in r
        html=c.get("/academy").text
        assert 'id="research-attempt"' in html and 'id="research-resume"' in html
