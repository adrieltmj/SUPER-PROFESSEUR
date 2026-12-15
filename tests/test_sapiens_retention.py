import pytest
from collections import Counter
from super_professeur.sapiens_retention import anchors, generate, compare
from super_professeur.sapiens_curriculum import generate as original
from super_professeur.sapiens_curriculum_v2 import generate as v2

@pytest.fixture(scope="module")
def rows():return generate()

def report(rows,bad=False):
    return {"total":len(rows),"records":[{"id":r["id"],"completed":True,
              "output":"UNSUPPORTED" if bad else r["chosen"]} for r in rows]}

def test_anchors_original_training_only():
    a=anchors()
    assert a==anchors() and len(a)==48
    assert all(r in original()["train"] for r in a)
    assert set(Counter((r["family"],r["language"]) for r in a).values())=={4}

def test_fresh_legacy(rows):
    assert len(rows)==72 and len({r["id"] for r in rows})==72
    assert not {r["question"] for r in rows}.intersection(r["question"] for group in v2().values() for r in group)

def test_perfect_retention(rows):
    r=report(rows)
    result=compare(r,r,rows)
    assert result["retention_passed"] and not result["independent_validation"]

def test_regression_not_hidden_by_gain(rows):
    b=report(rows)
    a=report(rows)
    b["records"][0]["output"]="UNSUPPORTED"
    a["records"][1]["output"]="UNSUPPORTED"
    result=compare(b,a,rows)
    assert result["before_correct"]==result["after_correct"]==71
    assert len(result["lost_ids"])==1 and not result["retention_passed"]

def test_weak_family_and_missing_inference(rows):
    b=report(rows,True)
    a=report(rows)
    for r in a["records"][:4]:r["output"]="UNSUPPORTED"
    assert not compare(b,a,rows)["retention_passed"]
    a=report(rows)
    a["records"][0].update(completed=False,output="")
    assert not compare(b,a,rows)["retention_passed"]

def test_reject_tampered_ids(rows):
    r=report(rows)
    r["records"][0]["id"]="bad"
    with pytest.raises(ValueError):compare(r,r,rows)
