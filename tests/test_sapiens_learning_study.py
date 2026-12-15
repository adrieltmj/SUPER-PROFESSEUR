import pytest
from super_professeur.sapiens_learning_study import analyze,DIMENSIONS
from super_professeur.sapiens_independent import digest

def fixture():
    plan={"candidate":"candidate-v1","comparison":"standard lesson","pretest_sha256":"a"*64,
          "posttest_sha256":"b"*64,"delayed_sha256":"c"*64,"rubric_sha256":"d"*64,
          "assignments":{f"p{i}":"candidate" if i<10 else "comparison" for i in range(20)}}
    obs=[{"id":f"p{i}","pre":50,"post":90 if i<10 else 70,"delayed":85 if i<10 else 65,
          "delay_hours":168,"unassisted":True,"rubric":dict.fromkeys(DIMENSIONS,4),"critical_error":False} for i in range(20)]
    review={"reviewer":"reviewer1","plan_sha256":digest(plan),"observations_sha256":digest(obs),
            **dict.fromkeys(("consent_reviewed","allocation_reviewed","equivalent_tests_reviewed","blinded_scoring_reviewed","no_assistance_reviewed","data_privacy_reviewed"),True)}
    return plan,obs,review

def run(p,o,r):
    r["observations_sha256"]=digest(o)
    return analyze(p,digest(p),o,r)

def test_pilot_only():
    p,o,r=fixture()
    result=run(p,o,r)
    assert result["pilot_thresholds_met"]
    assert not result["causal_effect_established"] and not result["automatic_promotion"]

@pytest.mark.parametrize("field,value",[("post",None),("unassisted",False),("delay_hours",167),("critical_error",True),("delayed",0)])
def test_fail_closed(field,value):
    p,o,r=fixture()
    o[0][field]=value
    assert not run(p,o,r)["pilot_thresholds_met"]

def test_no_excluding_dropout():
    p,o,r=fixture()
    o.pop()
    with pytest.raises(ValueError):run(p,o,r)

def test_tampering():
    p,o,r=fixture()
    o[0]["post"]=99
    with pytest.raises(ValueError):analyze(p,digest(p),o,r)

def test_review_required():
    p,o,r=fixture()
    r["consent_reviewed"]=False
    with pytest.raises(ValueError):run(p,o,r)
