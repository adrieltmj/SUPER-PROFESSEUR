from super_professeur.sapiens_knowledge_pilot import build_data, split_documents, metrics, quality

def test_split_and_training():
    splits=split_documents()
    assert {k:len(v) for k,v in splits.items()}=={"train":196,"validation":27,"test":27}
    rows,sets,manifest=build_data()
    assert len(rows)==392
    assert manifest["training_examples"]==392
    assert manifest["evaluation_examples"]=={"validation_selection":54,"test_selection":54,"learned_recall":27,"unseen_recall":27}
    heldout={d.id for k in ("validation","test") for d in splits[k]}
    assert not any(set(r["document_ids"])&heldout for r in rows)
    assert len({r["prompt"] for r in rows})==392
    assert build_data()[2]==manifest

def test_selection_balanced_and_swapped():
    _,sets,_=build_data()
    for name in ("validation_selection","test_selection"):
        rows=sets[name]
        assert sum(r["chosen"]=="A" for r in rows)==27
        for a,b in zip(rows[::2],rows[1::2]):
            assert a["concept"]==b["concept"] and a["document_ids"]==b["document_ids"][::-1]
            assert a["chosen"]=="A" and b["chosen"]=="B"
            assert metrics(a["chosen"],a)["exact"]
            assert not metrics(b["chosen"],a)["exact"]

def test_recall_proxy():
    rows,_,_=build_data()
    r=rows[0]
    assert metrics(r["chosen"],r)=={"exact":True,"lexical_f1":1.0}
    assert metrics("",r)["lexical_f1"]==0

def test_quality_does_not_promote():
    def group(n):
        return {"total":54,"completed":54,"both_orders_correct":n,
                "records":[{"id":str(i),"exact":i<2*n} for i in range(54)]}
    def recall(v):
        return {"total":27,"completed":27,"mean_lexical_f1":v,
                "records":[{"id":str(i)} for i in range(27)]}
    before={"validation_selection":group(10),"test_selection":group(10),"learned_recall":recall(.1),"unseen_recall":recall(.1)}
    after={"validation_selection":group(22),"test_selection":group(22),"learned_recall":recall(.2),"unseen_recall":recall(.1)}
    assert quality(before,after)["experimental_gate_passed"]
    assert not quality(before,after)["automatic_promotion"]
    after["test_selection"]["records"][0]["exact"]=False
    assert not quality(before,after)["experimental_gate_passed"]


def test_training_signature_and_budget():
    import inspect
    import pytest
    from super_professeur.sapiens_training import train
    rows,_,_=build_data()
    inspect.signature(train).bind(None,rows,lr=0.0003)
    with pytest.raises(ValueError,match="budget"):
        train(None,rows,lr=0.01)
    with pytest.raises(ValueError,match="budget"):
        train(None,[],lr=0.0003)

def test_real_optimizer_smoke():
    import pytest
    from types import SimpleNamespace
    torch=pytest.importorskip("torch")
    from super_professeur.sapiens_training import train
    class Tokenizer:
        eos_token_id=7
        pad_token_id=0
        def apply_chat_template(self,*args,**kwargs):
            return [1,2,3]
        def encode(self,*args,**kwargs):
            return [4,5]
    class Tiny(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.block=torch.nn.Module()
            self.block.q_proj=torch.nn.Linear(8,8)
            self.block.v_proj=torch.nn.Linear(8,8)
        def forward(self,input_ids,attention_mask,labels,use_cache):
            x=torch.nn.functional.one_hot(input_ids,num_classes=8).float()
            logits=self.block.v_proj(self.block.q_proj(x))
            loss=torch.nn.functional.cross_entropy(logits[:,:-1].reshape(-1,8),labels[:,1:].reshape(-1))
            return SimpleNamespace(loss=loss)
    cpu=SimpleNamespace(torch=torch,model=Tiny(),tokenizer=Tokenizer())
    rows,_,_=build_data()
    adapters,report=train(cpu,rows[:4],lr=0.0003)
    assert report["optimizer_steps"]==1
    assert report["learning_rate"]==0.0003
    assert report["weights_changed"] and report["base_unchanged"]
    assert report["adapter_before_sha256"]!=report["adapter_after_sha256"]
    assert report["base_before_sha256"]==report["base_after_sha256"]
    assert adapters
