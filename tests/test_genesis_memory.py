from copy import deepcopy
import pytest
from super_professeur.storage import Store
from super_professeur.genesis_memory import ResearchJournal,MAX_EVENTS
from super_professeur.genesis_certificates import checksum
from super_professeur.genesis_falsification import find

@pytest.fixture
def journal(tmp_path):
    store=Store(str(tmp_path/"research.sqlite3"));store.initialize()
    with store.connect() as db:
        db.executemany("INSERT INTO users(id,username,password_hash,created_at) VALUES(?,?,?,?)",
                       [(1,"researcher_one","unused",0),(2,"researcher_two","unused",0)])
    j=ResearchJournal(store,clock=lambda:100)
    j.initialize()
    return j,store

def start(j,user=1,topic="motion",head=None):
    return j.hypothesis(user,topic,"The polynomial is nonnegative.","Declared rational domain",expected_head=head)

def counterexample():
    return find({"domain":[["-1","1"]],"assumptions":[],"claim":{"relation":"ge",
                 "terms":[{"powers":[2],"coefficient":"1"},{"powers":[0],"coefficient":"-1"}]}})

def test_negative_result_revision_and_persistence(journal):
    j,store=journal
    a=start(j)
    b=j.record_evidence(1,"motion",counterexample(),expected_head=a["sha256"])
    assert b["payload"]["metadata"]["mathematical_result"]["mathematical_refutation"]
    c=j.review(1,"motion","reject","Counterexample found",expected_head=b["sha256"])
    d=j.revise(1,"motion","Restrict the domain.","Counterexample at zero.",expected_head=c["sha256"])
    other=ResearchJournal(store)
    h=other.history(1,"motion")
    assert [r["kind"] for r in h["events"]]==["hypothesis","evidence","review","revision"]
    assert h["events"][0]["payload"]["statement"]==a["payload"]["statement"]
    assert h["events"][1]["payload"]["metadata"]["reported_status"]=="counterexample_verified"
    assert other.audit(1,expected_head=d["sha256"])["external_head_matched"]
    assert other.verify_evidence(1,b["sha256"])["metadata"]==b["payload"]["metadata"]
    assert all(not r["eligible_for_neural_training"] and not r["eligible_for_teaching_as_fact"] for r in h["events"])

def test_owner_and_stale_head(journal):
    j,_=journal;a=start(j)
    assert j.history(2)["events"]==[]
    with pytest.raises(LookupError):j.history(2,"motion")
    with pytest.raises(LookupError):j.revise(2,"motion","new","why",expected_head=None)
    with pytest.raises(ValueError,match="Stale"):j.revise(1,"motion","new","why",expected_head=None)
    b=start(j,2)
    assert b["sha256"]!=a["sha256"]
    with pytest.raises(LookupError):j.verify_evidence(2,a["sha256"])

def test_interleaved_topics_link_both_chains(journal):
    j,_=journal;a=start(j)
    b=start(j,topic="energy",head=a["sha256"])
    c=j.revise(1,"motion","new","why",expected_head=b["sha256"])
    assert c["previous_sha256"]==b["sha256"] and c["topic_previous_sha256"]==a["sha256"]
    assert len(j.history(1,"motion")["events"])==2
    with pytest.raises(ValueError,match="already exists"):start(j,head=c["sha256"])

def test_forged_math_report_rejected_even_with_new_hash(journal):
    j,_=journal;a=start(j);r=counterexample()
    r["counterexample"]["point"]=["1"];r["counterexample"]["claim_value"]="0"
    r["sha256"]=checksum({k:v for k,v in r.items() if k!="sha256"})
    with pytest.raises(ValueError,match="does not refute"):j.record_evidence(1,"motion",r,expected_head=a["sha256"])
    assert j.audit(1)["event_count"]==1

def test_other_report_remains_quarantined(journal):
    j,_=journal;a=start(j)
    r={"protocol":"genesis-hypothesis-revision-v1","status":"revision_not_qualified","scientific_discovery_verified":True}
    r["sha256"]=checksum(r)
    b=j.record_evidence(1,"motion",r,expected_head=a["sha256"])
    assert b["payload"]["metadata"]["verification_scope"]=="checksum_only_unverified_report"
    assert b["payload"]["metadata"]["mathematical_result"] is None
    assert not b["eligible_for_teaching_as_fact"]
    with pytest.raises(ValueError,match="already recorded"):j.record_evidence(1,"motion",r,expected_head=b["sha256"])

def test_corruption_and_external_anchor(journal):
    j,store=journal;a=start(j)
    b=j.revise(1,"motion","new","why",expected_head=a["sha256"])
    with store.connect() as db:db.execute("DELETE FROM genesis_research_events WHERE user_id=1 AND sequence=2")
    assert j.audit(1)["chain_consistent"]
    with pytest.raises(ValueError,match="External head"):j.audit(1,expected_head=b["sha256"])
    with store.connect() as db:db.execute("UPDATE genesis_research_events SET sha256='bad' WHERE user_id=1")
    with pytest.raises(RuntimeError,match="integrity"):j.history(1)

@pytest.mark.parametrize("kind",["bad_topic","blank","oversize","invalid_review","bad_report","bad_head","nonfinite"])
def test_validation(journal,kind):
    j,_=journal;a=start(j)
    with pytest.raises(ValueError):
        if kind=="bad_topic":start(j,topic="../bad",head=a["sha256"])
        elif kind=="blank":j.revise(1,"motion"," ","why",expected_head=a["sha256"])
        elif kind=="oversize":j.revise(1,"motion","x"*2001,"why",expected_head=a["sha256"])
        elif kind=="invalid_review":j.review(1,"motion","promote_to_fact","why",expected_head=a["sha256"])
        elif kind=="bad_report":j.record_evidence(1,"motion",{"sha256":"bad"},expected_head=a["sha256"])
        elif kind=="bad_head":j.revise(1,"motion","new","why",expected_head="bad")
        else:j.record_evidence(1,"motion",{"value":float("nan")},expected_head=a["sha256"])
    assert j.audit(1)["event_count"]==1

def test_capacity_without_silent_deletion(journal,monkeypatch):
    j,_=journal
    monkeypatch.setattr("super_professeur.genesis_memory.MAX_EVENTS",2)
    a=start(j);b=j.revise(1,"motion","new","why",expected_head=a["sha256"])
    with pytest.raises(ValueError,match="capacity"):j.revise(1,"motion","newer","why",expected_head=b["sha256"])
    assert len(j.history(1)["events"])==2
