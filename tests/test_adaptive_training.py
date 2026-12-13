import pytest
from super_professeur.sapiens_adaptive_training import corpus,quality,verify_historical
from super_professeur.sapiens_training import score

@pytest.fixture(scope="module")
def data():return corpus()

def test_corpus(data):
    train,sets=data
    assert len(train)==320
    assert {k:len(v) for k,v in sets.items()}=={"validation":48,"transfer":48,"fresh_transfer":48}
    assert len({r["question"] for r in train+sum(sets.values(),[])})==464
    assert not {r["chosen"] for r in train}&{r["chosen"] for r in sets["fresh_transfer"]}
    assert all(score(r["chosen"],r)["correct"] for r in train+sum(sets.values(),[]))

def test_balanced(data):
    train,sets=data
    assert sum(r["language"]=="fr" for r in train)==160

def fixture(n):
    return {"total":48,"completed":48,"correct":n,
            "records":[{"id":str(i),"correct":i<n} for i in range(48)]}

def test_quality():
    b={k:fixture(12) for k in ("validation","transfer","fresh_transfer")}
    a={k:fixture(40) for k in b}
    h={"after":{"validation":fixture(29),"transfer":fixture(12)}}
    assert quality(b,a,h)["pilot_quality_passed"]
    a["fresh_transfer"]=fixture(35)
    assert not quality(b,a,h)["pilot_quality_passed"]

def test_historical_regression():
    b={k:fixture(12) for k in ("validation","transfer","fresh_transfer")}
    a={k:fixture(40) for k in b}
    h={"after":{"validation":fixture(29),"transfer":fixture(12)}}
    a["validation"]["records"][20]["correct"]=False
    assert not quality(b,a,h)["pilot_quality_passed"]
