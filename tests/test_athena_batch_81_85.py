import pytest
from super_professeur.athena_curriculum import course
from super_professeur.athena_adaptive import SKILLS
from super_professeur.athena_reasoning_assessment import assess_equation
from super_professeur.athena_professional import design_workshop,alternatives
from super_professeur.athena_autonomy import assess

def test_course():
    class A:
        def profile(self,owner):
            assert owner==7
            return {"skills":[{"skill":s,"distinct_correct":0,"prerequisites_ready":not p,"review_due":True} for s,(_,p) in SKILLS.items()]}
    r=course(A(),7,"physics")
    assert [m["skill"] for m in r["modules"]]==["arithmetic","equations","speed","energy"]
    assert r["estimated_minutes"]==80 and not r["accreditation"]

def test_proof():
    steps=[{"operation":"add_both","value":"-3","state":["2","0","6"]},{"operation":"divide_both","value":"2","state":["1","0","3"]}]
    r=assess_equation(["2","3","9"],steps,"3")
    assert r["reasoning_certificate_complete"] and r["valid_steps"]==2
    steps[1]["state"]=["1","0","4"]
    r=assess_equation(["2","3","9"],steps,"3")
    assert r["answer_correct"] and not r["reasoning_certificate_complete"] and r["first_invalid_step"]==2

def test_workshop():
    r=design_workshop("100","50","20","1000")
    assert r["reference"]["mass_kg"]=="1/10" and not r["manufacturing_certified"]
    r=alternatives("1000","20","20","20",[
        {"length":"10","width":"10","height":"10"},
        {"length":"20","width":"10","height":"5"},
        {"length":"20","width":"20","height":"20"}])
    assert r["best_submitted_candidate"]["surface_mm2"]=="600"
    assert r["alternatives"][2]["failed_constraints"]==["volume"]
    assert not r["creativity_measured"]

def test_autonomy():
    class S:
        def get(self,owner,ident):
            if owner!=7:raise LookupError()
            return {"phase":"completed","project":ident,"guided_first_try_without_hint":3,"transfer_correct":True}
    s=S()
    r=assess(s,7,["journey","circuit","measurement"])
    assert r["signal"]=="bounded_transfer_evidence" and not r["general_autonomy_certified"]
    assert assess(s,7,["journey"])["signal"]=="more_practice_or_evidence_needed"
    with pytest.raises(LookupError):assess(s,8,["journey"])
    with pytest.raises(ValueError):assess(s,7,["journey","journey"])
