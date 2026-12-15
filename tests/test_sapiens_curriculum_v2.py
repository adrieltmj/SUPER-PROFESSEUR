import pytest
from super_professeur.sapiens_curriculum import generate as old
from super_professeur.sapiens_curriculum_v2 import generate, validate, TRAIN, TRANSFER
from super_professeur.sapiens_training import score

@pytest.fixture(scope="module")
def splits():
    return generate()

def test_sizes_and_determinism(splits):
    assert splits == generate()
    m = validate(splits)
    assert m["counts"] == {"train":384,"validation":48,"transfer":48}
    assert m["old_evaluation_rows_used"] == 0
    assert all(v["fr"] == v["en"] for v in m["languages"].values())

def test_old_train_preserved_no_old_evaluation(splits):
    previous = old()
    assert splits["train"][:192] == previous["train"]
    excluded = {r["question"] for k in ("validation","transfer") for r in previous[k]}
    assert not excluded.intersection(r["question"] for v in splits.values() for r in v)

def test_structural_transfer_separate(splits):
    assert {r["family"] for r in splits["transfer"]} == set(TRANSFER)
    assert not set(TRANSFER).intersection(r["family"] for r in splits["train"])
    assert {r["family"] for r in splits["validation"]} == set(TRAIN)

def test_targets_and_negative_examples(splits):
    for r in splits["train"][192:] + splits["validation"] + splits["transfer"]:
        assert score(r["chosen"],r)["correct"]
        assert not score(r["rejected"],r)["correct"]

def test_mutated_target_rejected(splits):
    changed = {k:list(v) for k,v in splits.items()}
    changed["train"][0] = {**changed["train"][0],"chosen":"N1-N2"}
    with pytest.raises(ValueError):
        validate(changed)
