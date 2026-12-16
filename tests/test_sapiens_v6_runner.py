import pytest
from super_professeur.sapiens_curriculum import digest
from super_professeur.sapiens_v6_experiment import experiment
from super_professeur.sapiens_v6_runner import authorize,prepare,check_deadline,BudgetExceeded

def test_authorization():
    h=digest(experiment())
    for mode,confirm in [("train","PREFLIGHT-V6"),("train",None),("preflight","TRAIN-V6"),("plan","TRAIN-V6")]:
        with pytest.raises(ValueError):authorize(mode,confirm,h)
    with pytest.raises(ValueError):authorize("train","TRAIN-V6","a"*64)
    authorize("preflight","PREFLIGHT-V6",h)
    authorize("train","TRAIN-V6",h)

def test_budget():
    with pytest.raises(BudgetExceeded):check_deadline(-1)

def test_prepared_batches():
    class Tiny:
        eos_token_id=0
        def apply_chat_template(self,*args,**kwargs):return [1,2,3]
        def encode(self,*args,**kwargs):return [4,5]
    p,entries=prepare(Tiny())
    assert len(entries)==24 and p["positives"]==96
    assert all(len(pos)==4 and len(neg)<=2 for pos,neg in entries)
    assert sum(len(neg) for _,neg in entries)==p["negatives"]

def test_guard_before_side_effect(tmp_path):
    from super_professeur.sapiens_v6_runner import execute
    out=tmp_path/"not-created"
    with pytest.raises(ValueError):execute("train",None,digest(experiment()),tmp_path/"v3.zip",tmp_path/"v5.zip",out)
    assert not out.exists()
