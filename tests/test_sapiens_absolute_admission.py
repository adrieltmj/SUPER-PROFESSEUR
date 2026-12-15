import pytest
from super_professeur.sapiens_absolute_admission import corpus,review_status,token_audit,admission

@pytest.fixture(scope="module")
def data():
    return corpus()

def test_manifest_and_overlap(data):
    rows,m=data
    assert m["canonical_targets_checked"]==11504
    assert m["counts"]=={"train":8512,"validation":1496,"transfer":1496}
    assert m["translation_groups_checked"]==2560
    assert m["exact_prompt_duplicates"]==0
    assert not m["semantic_contamination_excluded"]
    assert any(x["split"]=="validation" and x["kind"]=="family" and x["source"]=="absolute_methods" and x["count"]==512 for x in m["overlap"])
    assert not any(x["split"]=="transfer" and x["kind"]=="family" and x["source"]=="absolute_methods" for x in m["overlap"])

def test_review_bindings(data):
    _,m=data
    assert all(x["status"]=="missing" for x in review_status(m).values())
    item={"corpus_sha256":m["sources"]["baseline"]["sha256"],"rights_status":"approved","scientific_status":"pending","rights_reference":"test rights record","scientific_reference":"test review","reviewer":"test reviewer"}
    assert review_status(m,{"baseline":item})["baseline"]["status"]=="blocked"
    assert review_status(m,{"baseline":item|{"scientific_status":"approved"}})["baseline"]["status"]=="declared_approved"
    with pytest.raises(ValueError):review_status(m,{"baseline":item|{"corpus_sha256":"0"*64}})
    with pytest.raises(ValueError):review_status(m,{"unknown":item})

def test_token_audit_contract(data):
    rows,m=data
    class FakeTokenizer:
        eos_token_id=99
        def apply_chat_template(self,*args,**kwargs):return [1,2,3]
        def encode(self,*args,**kwargs):return [4,5]
    cfg={"max_length":1024,"generation_tokens":256}
    t=token_audit(rows,m,FakeTokenizer(),cfg)
    assert t["all_examples_checked"]==11504
    assert t["token_audit"]["truncated_examples"]==0
    assert not t["training_performed"]
    with pytest.raises(ValueError):token_audit(rows,m,FakeTokenizer(),{"max_length":4,"generation_tokens":3})

def test_no_unreviewed_admission():
    r=admission()
    assert not r["preliminary_checks_passed"]
    assert not r["training_authorized"]
    assert not r["review_authenticity_independently_verified"]
