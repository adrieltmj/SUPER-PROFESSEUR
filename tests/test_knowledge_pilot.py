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
