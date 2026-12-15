import pytest
from super_professeur.science import digest
from super_professeur.sapiens_absolute_pretraining import validate,prepare,compare

def documents():
    docs=[]
    for i,(split,role) in enumerate((("train","new"),("train","replay"),("validation","new"),("validation","replay"))):
        # Fixtures are synthetic, not actual rights approvals.
        text=(chr(65+i)+" test text about a distinct topic. ")*10
        docs.append({"id":f"d{i}","work_id":f"w{i}","language":"en","split":split,"role":role,"text":text,"text_sha256":digest(text),"source":"test fixture","rights":"project_owned","rights_reference":"fixture only","scientific_reference":"fixture only","reviewer":"test","review_status":"approved","contains_private_data":False})
    return docs

def test_rights_and_isolation():
    docs=documents()
    assert validate(docs)["documents"]==4
    for change in ({"rights":"unknown"},{"review_status":"pending"},{"contains_private_data":True},{"text_sha256":"0"*64},{"work_id":"w2"}):
        with pytest.raises(ValueError):validate([docs[0]|change]+docs[1:])
    with pytest.raises(ValueError):validate(docs[:3])

class FakeTokenizer:
    eos_token_id=999
    def encode(self,text,add_special_tokens=False):
        # Unique fixture tokens across documents and positions.
        return [1000+ord(text[0])*1000+i for i in range(len(text))]

def test_causal_blocks_and_retention():
    docs=documents();blocks,m=prepare(docs,FakeTokenizer(),block_size=128)
    assert m["truncated_tokens"]==0 and not m["training_authorized"]
    for split,items in blocks.items():
        for d in (x for x in docs if x["split"]==split):
            rows=[r for r in items if r["document_id"]==d["id"]]
            assert sum(len(r["input_ids"])-1 for r in rows)==len(d["text"])
            assert rows[-1]["input_ids"][-1]==999
            for a,b in zip(rows,rows[1:]):assert a["input_ids"][-1]==b["input_ids"][0]
    val=blocks["validation"]
    before={b["id"]:{"target_tokens":len(b["input_ids"])-1,"nll_sum":str(2*(len(b["input_ids"])-1))} for b in val}
    after={b["id"]:v|{"nll_sum":str(v["target_tokens"] if b["role"]=="new" else 2*v["target_tokens"])} for b in val for v in [before[b["id"]]]}
    assert compare(val,before,after)["text_retention_gate_passed"]
    bad={b["id"]:v|{"nll_sum":str(3*v["target_tokens"])} for b in val for v in [after[b["id"]]]}
    assert not compare(val,before,bad)["text_retention_gate_passed"]
    with pytest.raises(ValueError):compare(val,before,{})
    with pytest.raises(ValueError):prepare(docs,FakeTokenizer(),max_train_tokens=100)
