from copy import deepcopy
import pytest
from super_professeur.sapiens_curriculum_v3 import generate,validate,VERSION
from super_professeur.sapiens_curriculum_v2 import generate as v2

@pytest.fixture(scope="module")
def splits():return generate()

def test_counts(splits):
    manifest=validate(splits)
    assert manifest["counts"]=={"train":576,"validation":96,"transfer":48}
    assert manifest["groups"]=={"train":64,"validation":32,"transfer":16}
    assert not manifest["training_performed"]

def test_preserve_previous_training(splits):
    assert splits["train"][:384]==v2()["train"]
    old={r["question"] for k in ("validation","transfer") for r in v2()[k]}
    assert not old.intersection(r["question"] for rows in splits.values() for r in rows)

def test_role_order_varies(splits):
    rows=[r for r in splits["train"] if r.get("origin")==VERSION and r["family"]=="stock" and r["task"]==0]
    assert len({r["chosen"] for r in rows})>=2

def test_no_context_crosses_splits(splits):
    groups=[{r["group"] for r in rows if "group" in r} for rows in splits.values()]
    assert all(not a.intersection(b) for i,a in enumerate(groups) for b in groups[i+1:])

def test_tamper(splits):
    bad=deepcopy(splits);bad["train"][-1]["expected"]="0"
    with pytest.raises(ValueError):validate(bad)
