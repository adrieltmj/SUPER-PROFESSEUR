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


def test_v2_gate(splits):
    from super_professeur.sapiens_training_v2 import compare
    evaluation = {k:splits[k] for k in ("validation","transfer")}
    evaluation["retention"] = old()["validation"]
    def report(rows, n):
        records = []
        for i,row in enumerate(rows):
            output = row["chosen"] if i < n else row["rejected"]
            records.append({"id":row["id"],"family":row["family"],"language":row["language"],
                            "completed":True,"output":output,**score(output,row)})
        return {"total":len(rows),"completed":len(rows),"records":records,
                "correct":sum(r["correct"] for r in records),
                "candidates":sum(r["candidate"] for r in records),
                "exact_expressions":sum(r["exact_expression"] for r in records)}
    before = {k:report(v,10) for k,v in evaluation.items()}
    after = {k:report(v,40) for k,v in evaluation.items()}
    result = compare(before,after,evaluation)
    assert result["pilot_quality_passed"] and not result["automatic_promotion"]
    after["retention"] = report(evaluation["retention"],9)
    assert not compare(before,after,evaluation)["pilot_quality_passed"]
