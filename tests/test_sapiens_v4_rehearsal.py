from collections import Counter
import pytest
from super_professeur.sapiens_v4_rehearsal import rehearsal,plan,validate,OLD_SOURCES

def test_rehearsal_coverage():
    r=rehearsal()
    assert {k:len(v) for k,v in r.items()}=={"v1":48,"v2":48,"v3":48,"direct_v3":40}
    for family in ("logic","pedagogy","uncertainty"):
        for lang in ("en","fr"):
            assert Counter(x["chosen"] for x in r["direct_v3"] if x["family"]==family and x["language"]==lang)=={"YES":2,"NO":2}
    assert set(Counter(x["group"] for x in r["v3"]).values())=={3}

def test_schedule():
    p=plan()
    report=validate(p)
    assert report["examples"]==832 and report["planned_batches"]==208
    assert report["batches_with_rehearsal"]==184
    assert report["training_performed"] is False
    assert p==plan()
    assert len({x["id"] for b in p for x in b})==832
    assert all(len(b)==4 for b in p)

def test_reject_altered_schedule():
    p=plan();p[0][0]=p[0][1].copy()
    with pytest.raises(ValueError):validate(p)
