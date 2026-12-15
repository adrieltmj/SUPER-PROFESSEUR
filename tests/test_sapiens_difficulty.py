import pytest
from super_professeur.sapiens_curriculum_v3 import generate
from super_professeur.sapiens_difficulty import schedule,difficulty,TIERS
from super_professeur.sapiens_curriculum import digest

@pytest.fixture(scope="module")
def rows():return generate()["train"]

def test_exact_exposure(rows):
    order,m=schedule(rows)
    assert sorted(order)==list(range(576))
    assert m["order_sha256"]==digest([rows[i]["id"] for i in order])
    assert m["repeated_examples"]==0
    assert m["evaluation_examples_used"]==0
    assert sum(p["examples"] for p in m["stages"])==576
    assert m["stages"][-1]["end_step"]==144

def test_progression_and_rehearsal(rows):
    _,m=schedule(rows)
    first,mid,last=m["stages"]
    assert first["tiers"]["fundamental"]/first["examples"]>last["tiers"]["fundamental"]/last["examples"]
    assert first["tiers"]["advanced"]/first["examples"]<last["tiers"]["advanced"]/last["examples"]
    for stage in (first,mid,last):
        assert all(stage["tiers"][tier]>0 for tier in TIERS)
        assert set(stage["languages"])=={"en","fr"}
        assert stage["examples"]%4==0

def test_deterministic(rows):
    assert schedule(rows)==schedule(rows)

def test_reject_eval_and_mutation(rows):
    with pytest.raises(ValueError):schedule(generate()["validation"])
    with pytest.raises(ValueError):schedule(list(reversed(rows)))

def test_difficulty_proxy():
    assert difficulty({"chosen":"N1+N2","question":"There are 7 and 8 items."})=="fundamental"
    assert difficulty({"chosen":"N1+N2","question":"There are 7 and 8 items, plus 9 elsewhere."})=="intermediate"
    assert difficulty({"chosen":"N1*N2-N3*N4","question":"Values 7, 8, 9 and 10."})=="advanced"
