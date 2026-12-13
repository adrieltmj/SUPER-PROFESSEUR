from copy import deepcopy
import pytest
from super_professeur.knowledge import SEEDS
from super_professeur.sapiens_knowledge_pilot import split_documents
from super_professeur.sapiens_neural_curriculum import build_data,partitions,validate,digest

def test_curriculum_partition_and_historical_reservation():
    rows,manifest=build_data()
    assert manifest["concept_counts"]=={"train":169,"validation":27,"test":27,"additional_holdout":27}
    assert manifest["row_counts"]=={"train":338,"validation":54,"test":54,"additional_holdout":54}
    old=split_documents()
    assert manifest["documents"]["test"]==[{"id":d.id,"sha256":d.digest} for d in old["test"]]
    assert manifest["documents"]["validation"]==[{"id":d.id,"sha256":d.digest} for d in old["validation"]]
    train={d["id"] for d in manifest["documents"]["train"]}
    held={d["id"] for k in ("validation","test","additional_holdout") for d in manifest["documents"][k]}
    assert len(train|held)==250 and not train&held
    assert all(set(r["document_ids"])<=train for r in rows["train"])
    assert all(len({r["domain"] for r in rows[k]})==27 for k in rows)
    assert not manifest["training_performed"] and not manifest["independent_validation"]

def test_pair_balance_and_reproducibility():
    rows,m=build_data()
    assert build_data(reversed(SEEDS))==(rows,m)
    for name,group in rows.items():
        assert m["row_sha256"][name]==digest(group)
        for a,b in zip(group[::2],group[1::2]):
            assert a["chosen"]=="A" and b["chosen"]=="B"
            assert a["rejected"]=="B" and b["rejected"]=="A"
            assert a["document_ids"]==b["document_ids"][::-1]
            assert a["pair_id"]==b["pair_id"]
            assert a["prompt"]!=b["prompt"]

def test_reject_leakage_and_broken_labels():
    splits=partitions()
    rows,_=build_data()
    bad=deepcopy(rows)
    bad["train"][0]["document_ids"][1]=splits["test"][0].id
    with pytest.raises(ValueError,match="Held-out"):validate(splits,bad)
    bad=deepcopy(rows);bad["train"][1]["chosen"]="A"
    with pytest.raises(ValueError,match="Mirrored"):validate(splits,bad)
    bad=deepcopy(rows);bad["test"][0]["prompt"]="Different prompt"
    with pytest.raises(ValueError,match="Mirrored"):validate(splits,bad)
