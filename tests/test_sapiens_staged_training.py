import pytest
from super_professeur.sapiens_staged_training import curriculum,assess,run

def test_curriculum():
    _,stages,heldout,r=curriculum()
    assert r["stage_counts"]=={"fundamentals":32,"science":32,"reasoning":32,"pedagogy":12}
    assert r["evaluation_counts"]=={"validation":10,"transfer":10}
    assert len(set(r["training_ids"]))==108
    assert not set(r["training_ids"])&set(r["evaluation_ids"])

def test_paired():
    _,_,heldout,_=curriculum()
    correct={s:{r["id"]:r["completion"] for r in v} for s,v in heldout.items()}
    wrong={s:{r["id"]:"not an answer" for r in v} for s,v in heldout.items()}
    r=assess(heldout,wrong,correct)
    assert r["splits"]["validation"]["after"]==10
    assert r["splits"]["transfer"]["after"]==10
    assert not r["expert_quality_certified"]
    assert assess(heldout,correct,wrong)["splits"]["transfer"]["lost"]==10

def test_authorization(tmp_path):
    with pytest.raises(ValueError):run(tmp_path/"blocked")
    assert not (tmp_path/"blocked").exists()
