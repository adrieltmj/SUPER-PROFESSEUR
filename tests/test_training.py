from super_professeur.sapiens_training import encode,score,compare,CORPUS
from super_professeur.sapiens_curriculum import generate,digest

def test_pinned_corpus():
    assert digest(generate())==CORPUS

def test_completion_only():
    class Tokenizer:
        eos_token_id=99
        def apply_chat_template(self,*a,**k):return [1,2,3]
        def encode(self,*a,**k):return [4,5]
    x,y=encode(Tokenizer(),{"prompt":"Q","chosen":"N1+N2"})
    assert x==[1,2,3,4,5,99] and y==[-100,-100,-100,4,5,99]

def test_score():
    row=generate()["train"][0]
    assert score(row["chosen"],row)["correct"]
    assert not score(row["rejected"],row)["correct"]
    assert not score("arbitrary prose",row)["candidate"]

def fixture(n):
    return {"total":48,"completed":48,"correct":n,
            "records":[{"id":str(i),"correct":i<n} for i in range(48)]}

def test_quality_accepts_only_pilot():
    b={k:fixture(20) for k in ("validation","transfer")}
    a={k:fixture(40) for k in b}
    r=compare(b,a)
    assert r["pilot_quality_passed"] and not r["external_quality_gate_passed"] and not r["automatic_promotion"]

def test_quality_rejects_regression_or_no_gain():
    b={k:fixture(40) for k in ("validation","transfer")}
    a={k:fixture(40) for k in b}
    assert not compare(b,a)["pilot_quality_passed"]
    a["transfer"]=fixture(39)
    assert not compare(b,a)["pilot_quality_passed"]

def test_quality_rejects_mismatched_cases():
    b={k:fixture(20) for k in ("validation","transfer")}
    a={k:fixture(40) for k in b}
    a["transfer"]["records"][0]["id"]="changed"
    assert not compare(b,a)["pilot_quality_passed"]
