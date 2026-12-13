from collections import Counter,defaultdict
from super_professeur.sapiens_knowledge_paired import paired_data, EVALUATION_SHA256, pair_correct, read_historical
from super_professeur.sapiens_knowledge_pilot import split_documents
import pytest

def test_paired_training_design():
    rows,sets,manifest=paired_data()
    assert len(rows)==512
    assert Counter(r["task"] for r in rows)=={"recall":196,"selection":316}
    groups=defaultdict(list)
    for row in rows:
        if row["task"]=="selection":groups[row["concept"]].append(row)
    assert len(groups)==158
    for a,b in groups.values():
        assert a["chosen"]=="A" and b["chosen"]=="B"
        assert a["document_ids"]==b["document_ids"][::-1]
    assert len({r["domain"] for r in rows if r["task"]=="selection"})==27
    splits=split_documents()
    forbidden={d.id for part in ("validation","test") for d in splits[part]}
    assert not any(set(r["document_ids"]) & forbidden for r in rows)
    assert manifest["evaluation_sha256"]==EVALUATION_SHA256
    assert manifest["evaluation_scope"]=="reused_v1_development_diagnostic"
    assert paired_data()[2]==manifest

def test_paired_metric():
    assert pair_correct({"records":[{"concept":"x","exact":True},{"concept":"x","exact":True},
                                  {"concept":"y","exact":True},{"concept":"y","exact":False}]})=={"x"}

def test_historical_integrity(tmp_path):
    p=tmp_path/"report.json"
    p.write_text("{}")
    with pytest.raises(ValueError,match="hash mismatch"):
        read_historical(p,{})
