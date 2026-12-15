import pytest
from super_professeur.storage import Store
from super_professeur.auth import Auth
from super_professeur.prometheus_documents import Documents
from super_professeur.prometheus_freshness import Freshness,transmission
from super_professeur.veritas_review import Review
from super_professeur.sapiens_replay_guard import prepare,retention
from super_professeur.sapiens_unified import build
from super_professeur.sapiens_expanded import generate

def test_watch(tmp_path):
    s=Store(str(tmp_path/"db.sqlite"));s.initialize()
    auth=Auth(s,3600);auth.register("student","long-test-password");auth.register("other","long-test-password")
    owner=auth.resolve(auth.login("student","long-test-password"))["id"]
    other=auth.resolve(auth.login("other","long-test-password"))["id"]
    d=Documents(s);d.initialize();now=[1000];w=Freshness(s,lambda:now[0]);w.initialize()
    doi="10.1234/watch"
    d.put(owner,doi,"Test","Old version","operator-owned","Author",True)
    watch=w.track(owner,doi,1)
    assert w.status(owner)["items"][0]["status"]=="unchanged"
    assert w.status(other)["items"]==[]
    now[0]+=86400
    assert w.status(owner)["items"][0]["status"]=="review_due"
    new=d.put(owner,doi,"Test","New version","operator-owned","Author",True)
    assert w.status(owner)["items"][0]["status"]=="source_changed"
    with pytest.raises(ValueError):w.refresh(owner,doi,watch["watch_sha256"],watch["document_sha256"])
    r=w.refresh(owner,doi,watch["watch_sha256"],new["sha256"])
    assert r["revision"]==2 and r["acknowledgement_only"]
    assert w.status(owner)["items"][0]["status"]=="unchanged"
    d.delete(owner,doi)
    assert w.status(owner)["items"][0]["status"]=="source_missing"

def test_transmission(tmp_path):
    s=Store(str(tmp_path/"db.sqlite"));s.initialize()
    auth=Auth(s,3600);auth.register("student","long-test-password")
    owner=auth.resolve(auth.login("student","long-test-password"))["id"]
    d=Documents(s);d.initialize();review=Review(s);review.initialize()
    refs=[]
    for doi in ("10.1234/one","10.1234/two"):
        r=d.put(owner,doi,"Test","Example evidence","operator-owned","Author",True)
        refs.append({"doi":doi,"document_sha256":r["sha256"],"start":0,"end":16,"role":"supports"})
    c=review.create(owner,"Claim",refs)
    review.decide(owner,c["id"],"supported_candidate","Local review")
    assert not transmission(review,owner,c["id"])["eligible_for_teaching_as_fact"]
    d.delete(owner,refs[0]["doi"])
    assert "outdated_evidence" in transmission(review,owner,c["id"])["reasons"]

def test_replay_and_retention():
    old,_,_=build();new=generate()
    train=old["train"][:2]+new["train"][:2]
    r=prepare([{"id":v["id"],"output":v["completion"] if i%2 else ""} for i,v in enumerate(train)],4)
    assert r["repair_examples"]==2 and r["retention_examples"]==2
    with pytest.raises(ValueError):prepare([{"id":old["validation"][0]["id"],"output":""}])
    after={s:{v["id"]:v["completion"] for v in old[s]+new[s]} for s in ("validation","transfer")}
    before={s:{k:"" for k in v} for s,v in after.items()}
    assert retention(before,after)["internal_gate_passed"]
    assert not retention(after,before)["internal_gate_passed"]
