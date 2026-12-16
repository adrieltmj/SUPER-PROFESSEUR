import pytest
from collections import Counter
from super_professeur.sapiens_curriculum import digest
from super_professeur.sapiens_v6_experiment import experiment
from super_professeur.sapiens_v6_reinforced import materials,reinforced_plan,LEGACY_SHA,prepare_reinforced
from super_professeur.sapiens_v6_runner import authorize,execute

def test_plan_preserves_legacy_and_budget():
    p=reinforced_plan();old=experiment()
    assert digest(old)==LEGACY_SHA and digest(p)!=LEGACY_SHA
    assert p["total_max_steps"]==48 and p["total_seconds"]==1800
    assert Counter(x["language"] for x in p["bridge_replacements"])=={"en":4,"fr":4}
    assert len(materials()["positive"])==96
    assert p["development_sha256"]==old["development_sha256"] and p["methods_sha256"]==old["methods_sha256"]
    for a,b in zip(p["entries"],old["entries"]):
        assert a["rate"]==b["rate"]
        assert [x for x in a["batch"] if x["source"]!="corrective"]==[x for x in b["batch"] if x["source"]!="corrective"]

def test_reinforced_preflight_only(tmp_path):
    p=reinforced_plan();h=digest(p)
    authorize("preflight","PREFLIGHT-V6-R1",h,"reinforced")
    for mode,confirm,key in (("train","TRAIN-V6",h),("preflight","PREFLIGHT-V6",h),("preflight","PREFLIGHT-V6-R1",LEGACY_SHA)):
        with pytest.raises(ValueError):authorize(mode,confirm,key,"reinforced")
    out=tmp_path/"not-created"
    with pytest.raises(ValueError):execute("train","TRAIN-V6",h,tmp_path/"a",tmp_path/"b",out,protocol="reinforced")
    assert not out.exists()

def test_tokenizer_contract():
    class Tiny:
        eos_token_id=0
        def apply_chat_template(self,*args,**kwargs):return [1,2]
        def encode(self,*args,**kwargs):return [3,4]
    r,entries=prepare_reinforced(Tiny())
    assert r["positives"]==96 and r["evaluation_checks"]==76 and len(entries)==24
    assert r["experiment_sha256"]==digest(reinforced_plan())
    assert r["negatives"]==sum(len(e[1]) for e in entries)
    class TooLong(Tiny):
        def encode(self,*args,**kwargs):return [1]*513
    with pytest.raises(ValueError):prepare_reinforced(TooLong())
