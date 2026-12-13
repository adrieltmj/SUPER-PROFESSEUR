import json
import hashlib
import pytest
from super_professeur.sapiens_curriculum import generate,validate,export,TRAIN_FAMILIES,TRANSFER_FAMILIES

@pytest.fixture(scope="module")
def corpus():return generate()

def test_counts_and_languages(corpus):
    m=validate(corpus)
    assert m["counts"]=={"train":192,"validation":48,"transfer":48}
    assert m["languages"]["train"]=={"en":96,"fr":96}
    assert m["all_targets_arithmetically_checked"]
    assert not m["training_performed"]

def test_structural_holdout(corpus):
    assert set(TRAIN_FAMILIES).isdisjoint(TRANSFER_FAMILIES)
    assert {r["family"] for r in corpus["transfer"]}==set(TRANSFER_FAMILIES)
    assert {r["family"] for r in corpus["train"]}==set(TRAIN_FAMILIES)
    assert max(v for r in corpus["train"] for v in r["values"])<min(v for r in corpus["validation"] for v in r["values"])

def test_wrong_alternatives(corpus):
    assert all(r["expected"]!=r["rejected_answer"] for rows in corpus.values() for r in rows)

def test_tamper(corpus):
    changed={k:list(v) for k,v in corpus.items()}
    changed["train"][0]={**changed["train"][0],"expected":"999"}
    with pytest.raises(ValueError):validate(changed)

def test_split_relabel(corpus):
    changed={k:list(v) for k,v in corpus.items()}
    changed["train"][0]=changed["transfer"][0]
    with pytest.raises(ValueError):validate(changed)

def test_export(tmp_path):
    m=export(tmp_path)
    for name,sha in m["files_sha256"].items():
        assert hashlib.sha256((tmp_path/name).read_bytes()).hexdigest()==sha
    train=[json.loads(line) for line in (tmp_path/"train.jsonl").read_text().splitlines()]
    assert len(train)==192
    assert all("expected" not in r and "rejected_answer" not in r for r in train)
    assert all(r["completion"]==r["chosen"]!=r["rejected"] for r in train)
