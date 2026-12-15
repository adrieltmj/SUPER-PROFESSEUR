import pytest
from super_professeur.sapiens_generalization import generate, compare, assess
from super_professeur.sapiens_curriculum_v2 import generate as curriculum

@pytest.fixture(scope="module")
def rows():
    return generate()

def report(rows,correct=True):
    return {"total":len(rows),"records":[{"id":r["id"],"completed":True,
        "output":r["chosen"] if correct else "UNSUPPORTED"} for r in rows]}

def test_disjoint_and_paired(rows):
    assert len(rows)==72 and len({r["group"] for r in rows})==24
    assert not {r["question"] for r in rows}.intersection(r["question"] for v in curriculum().values() for r in v)
    for i in range(0,len(rows),3):
        a,b,c=rows[i:i+3]
        assert a["expected"]==b["expected"]!=c["expected"]

def test_perfect_candidate_passes_synthetic_only(rows):
    result=compare(report(rows,False),report(rows))
    assert result["synthetic_robustness_passed"]
    assert result["after"]["robust_groups"]==24
    assert not result["independent_validation"]

def test_base_only_not_robust(rows):
    r=report(rows)
    for case,observation in zip(rows,r["records"]):
        if case["variant"]!="base":observation["output"]="UNSUPPORTED"
    assert not compare(report(rows,False),r)["synthetic_robustness_passed"]

def test_no_gain_not_passed(rows):
    r=report(rows)
    assert not compare(r,r)["synthetic_robustness_passed"]

def test_recompute_and_reject_tampering(rows):
    r=report(rows)
    r["records"][0].update(output="UNSUPPORTED",correct=True)
    assert assess(r,rows)["correct"]==71
    r["records"][0]["id"]="unknown"
    with pytest.raises(ValueError):assess(r,rows)
