from dataclasses import replace
import pytest
from super_professeur.athena_frontier_corpus import Example, prepare

BASE=Example("Solve x + 2 = 5","3","math",2,"linear-v1","synthetic fixture","original","test reviewer","train")

def test_manifest_reproducible():
    other=replace(BASE,prompt="Solve y squared = 9",answer="-3 or 3",family="quadratic-v1",difficulty=3,split="test")
    a=prepare([BASE,other])
    b=prepare([other,BASE])
    assert a["manifest"]==b["manifest"]
    assert a["manifest"]["train"]["count"]==1
    assert a["manifest"]["test"]["count"]==1
    assert not a["training_authorized"]
    assert not a["semantic_contamination_checked"]

def test_normalized_duplicate():
    with pytest.raises(ValueError):
        prepare([BASE,replace(BASE,prompt="  SOLVE X + 2 = 5  ")])

def test_family_leakage():
    with pytest.raises(ValueError):
        prepare([BASE,replace(BASE,prompt="Another equation",split="test")])

def test_external_holdout():
    with pytest.raises(ValueError):
        prepare([BASE],heldout_prompts=[BASE.prompt])
    with pytest.raises(ValueError):
        prepare([BASE],heldout_families=[BASE.family])

@pytest.mark.parametrize("changes",[{"difficulty":0},{"difficulty":True},{"rights":"unknown"},{"reviewer":""},{"domain":"unknown"},{"split":"unknown"}])
def test_invalid_record(changes):
    with pytest.raises(ValueError):
        prepare([replace(BASE,**changes)])
