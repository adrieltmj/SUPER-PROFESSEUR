import copy
import pytest
from super_professeur.sapiens_curriculum import generate as old
from super_professeur.sapiens_curriculum_v2 import generate, validate, export, TRANSFER_FAMILIES
from super_professeur.sapiens_training import score


@pytest.fixture(scope="module")
def splits():
    return generate()


def test_structure(splits):
    manifest = validate(splits)
    assert manifest["counts"] == {"train":448,"validation":48,"transfer":48}
    historic = old()
    assert splits["train"][:192] == historic["train"]
    excluded = {r["question"] for k in ("validation","transfer") for r in historic[k]}
    assert not excluded.intersection(r["question"] for r in splits["train"])
    assert not set(TRANSFER_FAMILIES).intersection(r["family"] for r in splits["train"])
    for name in ("train","validation","transfer"):
        rows = splits[name]
        assert sum(r["language"]=="fr" for r in rows) == len(rows)//2
        assert all(score(r["chosen"],r)["correct"] for r in rows)
        assert all(not score(r["rejected"],r)["correct"] for r in rows)


def test_changed_data_refused(splits):
    changed = copy.deepcopy(splits)
    changed["train"][0]["chosen"] = "N1"
    with pytest.raises(ValueError):
        validate(changed)


def test_reproducible_export(tmp_path):
    assert export(tmp_path/"a") == export(tmp_path/"b")
    for name in ("train.jsonl","validation.jsonl","transfer.jsonl","manifest.json"):
        assert (tmp_path/"a"/name).read_bytes() == (tmp_path/"b"/name).read_bytes()
