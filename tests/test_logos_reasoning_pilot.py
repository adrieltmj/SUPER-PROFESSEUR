from fractions import Fraction
from super_professeur.logos_reasoning_pilot import curriculum,metrics
from super_professeur.logos_intensive import normalize

def test_curriculum():
    d=curriculum()
    assert [len(d[s]) for s in ("train","development","transfer")]==[96,16,16]
    rows=sum(d.values(),[])
    assert len({r["id"] for r in rows})==128
    assert len({r["prompt"] for r in rows})==128
    for r in rows:
        assert normalize(r["chosen"])==r["expected"]
        assert isinstance(Fraction(r["expected"]),Fraction)
        assert " = " in r["chosen"]

def test_metrics():
    before=[{"id":"a","correct":False,"format_valid":False}]
    after=[{"id":"a","correct":True,"format_valid":True}]
    assert metrics(before,after)["gains"]==1
    assert metrics(after,before)["regressions"]==1
