from dataclasses import replace
import pytest
from super_professeur.storage import Store
from super_professeur.knowledge import Knowledge,SEEDS
from super_professeur.knowledge_corrections import CorrectionJournal

@pytest.fixture
def setup(tmp_path):
    store=Store(str(tmp_path/"journal.sqlite3"))
    store.initialize()
    k=Knowledge(store);k.initialize()
    j=CorrectionJournal(store);j.initialize()
    return store,k,j

def proposal(j,doc=None,body=None):
    doc=doc or SEEDS[0]
    return j.propose(doc.id,doc.digest,body or doc.body+" Précision éditoriale.",doc.source,"Correction proposée","author")

def test_quarantine_and_explicit_application(setup):
    store,k,j=setup
    original=SEEDS[0]
    key=proposal(j)
    assert proposal(j)==key
    assert j.inspect(key)["status"]=="quarantined"
    assert j.inspect(key)["proposal"]["candidate"]["status"]=="unreviewed"
    assert next(d for d in k.latest() if d.id==original.id)==original
    with pytest.raises(LookupError):j.apply(key,"operator")
    with pytest.raises(ValueError):j.review(key,"AUTHOR","approve","Evidence")
    j.review(key,"reviewer","approve","Evidence reviewed")
    assert j.inspect(key)["status"]=="approve"
    assert next(d for d in k.latest() if d.id==original.id)==original
    with pytest.raises(ValueError):j.apply(key,"reviewer")
    doc=j.apply(key,"operator")
    assert doc["revision"]==2 and doc["status"]=="curated_reference"
    assert j.inspect(key)["status"]=="applied"
    assert j.inspect(key)["application"]["published_sha256"]==doc["sha256"]
    assert not j.inspect(key)["independently_validated"]
    with pytest.raises(ValueError):j.apply(key,"operator")
    with store.connect() as db:
        assert db.execute("SELECT count(*) FROM knowledge WHERE id=?",(original.id,)).fetchone()[0]==2

def test_rejected_and_stale_proposal(setup):
    _,k,j=setup
    key=proposal(j)
    j.review(key,"reviewer","reject","Insufficient evidence")
    with pytest.raises(ValueError):j.apply(key,"operator")
    with pytest.raises(ValueError):j.review(key,"reviewer","approve","Other evidence")
    key2=proposal(j,body="Nouvelle proposition.")
    j.review(key2,"reviewer","approve","Evidence")
    k.add([replace(SEEDS[0],revision=2,status="rejected")])
    with pytest.raises(ValueError,match="Stale"):j.apply(key2,"operator")
    assert j.inspect(key2)["application"] is None

def test_validation_and_integrity(setup):
    store,k,j=setup
    with pytest.raises(ValueError):j.propose(SEEDS[0].id,"wrong","New","https://example.org","reason","author")
    with pytest.raises(ValueError):j.propose(SEEDS[0].id,SEEDS[0].digest,"New","http://example.org","reason","author")
    key=proposal(j)
    with store.connect() as db:
        db.execute("UPDATE knowledge_corrections SET checksum='bad' WHERE id=?",(key,))
    with pytest.raises(RuntimeError):j.inspect(key)
    with pytest.raises(RuntimeError):j.review(key,"reviewer","approve","Evidence")

def test_persistent_journal(setup):
    store,k,j=setup
    key=proposal(j)
    other=CorrectionJournal(store);other.initialize()
    assert other.inspect(key)==j.inspect(key)


def test_existing_proposal_identity_guard(setup):
    import json
    from super_professeur.knowledge_corrections import digest
    store,k,j=setup
    key=proposal(j)
    payload=j.inspect(key)["proposal"]
    payload["reason"]="Different reason"
    with store.connect() as db:
        db.execute("UPDATE knowledge_corrections SET payload=?,checksum=? WHERE id=?",(json.dumps(payload),digest(payload),key))
    with pytest.raises(RuntimeError,match="identity"):proposal(j)

def test_correction_invalid_types(setup):
    _,_,j=setup
    doc=SEEDS[0]
    for body,source in ((None,doc.source),(doc.body,None)):
        with pytest.raises(ValueError):j.propose(doc.id,doc.digest,body,source,"reason","author")
