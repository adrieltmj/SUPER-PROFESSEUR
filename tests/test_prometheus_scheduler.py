import pytest
from super_professeur.prometheus_scheduler import Scheduler
from super_professeur.science import Publication
from super_professeur.storage import Store

@pytest.fixture
def setup(tmp_path):
    store=Store(str(tmp_path/"schedule.db"))
    store.initialize()
    now=[100000]
    title=["Energy"]
    calls=[]
    def fake(provider,query,rows):
        calls.append(provider)
        return [Publication("10.1234/abc",title[0],2024)]
    s=Scheduler(store,clock=lambda:now[0],acquirer=fake)
    s.initialize()
    return s,now,title,calls

def test_versions(setup):
    s,now,title,calls=setup
    ident=s.add("crossref","energy")
    with pytest.raises(ValueError):
        s.run_due()
    assert s.run_due(allow_network=True)["status"]=="nothing_due"
    assert not calls
    s.enable(ident)
    assert s.run_due(allow_network=True)["changes"][0]["kind"]=="new_to_plan"
    assert s.doi.search("energy")
    assert s.run_due(allow_network=True)["status"]=="nothing_due"
    now[0]+=86400
    assert s.run_due(allow_network=True)["unchanged"]==1
    now[0]+=86400
    title[0]="Energy revised"
    result=s.run_due(allow_network=True)
    assert result["changes"][0]["previous"]["title"]=="Energy"
    assert not result["eligible_for_training"]
    assert len(s.history(ident))==3

def test_atomic_failure(setup,monkeypatch):
    s,now,title,calls=setup
    s.enable(s.add("crossref","energy"))
    def fail(*args,**kwargs):
        raise RuntimeError("private error")
    monkeypatch.setattr(s.doi,"ingest",fail)
    r=s.run_due(allow_network=True)
    assert r["status"]=="failed" and "private error" not in str(r)
    assert s.list()[0]["next_at"]==now[0]+172800
    with s.store.connect() as db:
        assert db.execute("SELECT count(*) FROM research_versions").fetchone()[0]==0

def test_budget(setup):
    s,now,title,calls=setup
    for i in range(9):
        s.enable(s.add("crossref",str(i)))
    for i in range(8):
        assert s.run_due(allow_network=True)["status"]=="success"
    assert s.run_due(allow_network=True)["status"]=="daily_budget_reached"
    assert len(calls)==8

def test_native(setup):
    from super_professeur.prometheus_native import record
    s,now,title,calls=setup
    s.acquirer=lambda *args:[record("arxiv","2401.12345","Quantum energy",2024)]
    s.enable(s.add("arxiv","energy"))
    assert s.run_due(allow_network=True)["stored"]==1
    assert s.native.search("energy")[0]["identifier"]=="2401.12345"

def test_expired_lease(setup):
    s,now,title,calls=setup
    ident=s.add("crossref","energy")
    s.enable(ident)
    with s.store.connect() as db:
        db.execute("UPDATE research_plans SET lease='dead',expires=? WHERE id=?",(now[0]-1,ident))
        db.execute("INSERT INTO research_runs(id,plan_id,started) VALUES('dead',?,?)",(ident,now[0]-500))
    assert s.run_due(allow_network=True)["status"]=="nothing_due"
    assert s.history(ident)[0]["status"]=="interrupted"
    assert not calls
