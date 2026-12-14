import pytest
from super_professeur.logos_teacher import pack_curriculum, verified_examples
from super_professeur.logos_distillation import compile_example, prepare

class TinyTokenizer:
    eos_token_id=2
    def apply_chat_template(self,messages,tokenize,add_generation_prompt):
        assert tokenize and add_generation_prompt
        return [3]+[ord(c)+10 for c in messages[0]["content"]]+[4]
    def encode(self,text,add_special_tokens):
        assert not add_special_tokens
        return [ord(c)+10 for c in text]

def test_completion_mask_and_reproducible_manifest():
    tok=TinyTokenizer()
    r=prepare(tok,{},examples=16)
    assert r==prepare(tok,{},examples=16)
    assert r["manifest"]["examples"]==16
    assert r["manifest"]["input_tokens"]==sum(len(x["input_ids"]) for x in r["rows"])
    assert not r["manifest"]["training_performed"]
    for row in r["rows"]:
        assert row["labels"][0]==-100
        assert row["labels"][-1]==2
        assert len(row["labels"])==len(row["attention_mask"])==len(row["input_ids"])
        assert all(y==-100 or y==x for x,y in zip(row["input_ids"],row["labels"]))

def test_reject_untrusted_and_held_out():
    tok=TinyTokenizer()
    for split in ("validation","transfer"):
        with pytest.raises(ValueError):
            compile_example(tok,verified_examples(pack_curriculum()[split],split)[0])
    row=verified_examples(pack_curriculum()["train"],"train")[0]
    with pytest.raises(ValueError):
        compile_example(tok,{**row,"chosen":"invented"})
    assert compile_example(tok,row)["id"]==row["id"]

def test_budget_and_baseline():
    tok=TinyTokenizer()
    with pytest.raises(ValueError,match="Token budget"):
        prepare(tok,{},examples=8,token_budget=1)
    with pytest.raises(ValueError,match="Sequence"):
        prepare(tok,{},examples=8,max_length=16)
    probes=verified_examples(pack_curriculum()["validation"],"validation")
    preds={r["id"]:("wrong" if r["topic"]=="mean" else r["expected"]) for r in probes}
    a=prepare(tok,preds,examples=32,strategy="adaptive")
    b=prepare(tok,preds,examples=32,strategy="uniform")
    assert a["manifest"]["examples"]==b["manifest"]["examples"]==32
    assert a["manifest"]["sha256"]!=b["manifest"]["sha256"]
    assert not a["manifest"]["held_out_used"]
