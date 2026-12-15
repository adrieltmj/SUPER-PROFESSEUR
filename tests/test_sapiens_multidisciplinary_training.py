from collections import Counter
import pytest
from super_professeur.sapiens_multidisciplinary_training import direct_rows,mixed_corpus
from super_professeur.sapiens_multidisciplinary import generate as evaluation
from super_professeur.sapiens_curriculum_v3 import generate as v3
from super_professeur.sapiens_curriculum import digest

def test_direct_balance():
    rows=direct_rows()
    assert len(rows)==80
    assert Counter(r["family"] for r in rows)=={k:16 for k in ("math","science","logic","pedagogy","uncertainty")}
    assert Counter(r["language"] for r in rows)=={"en":40,"fr":40}

def test_evaluation_excluded():
    prompts,_=evaluation()
    assert not {r["prompt"].casefold() for r in prompts}&{r["prompt"].casefold() for r in direct_rows()}

def test_rehearsal_groups_and_commitment():
    rows,m=mixed_corpus()
    assert len(rows)==176 and m["corpus_sha256"]==digest(rows)
    assert len({r["id"] for r in rows})==176
    train={r["id"] for r in v3()["train"]}
    assert all(r["id"] in train for r in rows[:96])
    assert set(Counter(r["group"] for r in rows[48:96]).values())=={3}
    assert m["evaluation_examples_used"]==0
    assert mixed_corpus()==(rows,m)

def test_existing_adapter_required():
    from super_professeur.sapiens_multidisciplinary_training import continue_multidisciplinary
    with pytest.raises(ValueError):continue_multidisciplinary(None,{})
