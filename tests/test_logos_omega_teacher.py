from fractions import Fraction
import pytest
from super_professeur.logos_omega_teacher import (lesson,corpus,packet,receive,audit,DOMAINS,LEVELS,LANGS,TOTAL)
from super_professeur.logos_omega_foundation import suite

def test_full_teacher_audit():
    r=audit()
    assert r["examples"]==r["arithmetic_verified"]==10800==TOTAL
    assert r["unique_problem_ids"]==5400
    assert len(r["cells"])==36
    assert set(r["cells"].values())=={300}
    assert not r["training_performed"] and not r["external_validation"]

def test_curriculum_separation():
    held=[r for rows in suite().values() for r in rows]
    assert len(held)==2400
    for row in corpus():
        p=row["parameters"]
        assert row["split"]=="train"
        if row["topic"]=="fraction_addition":
            assert Fraction(p[0])>=100
        else:
            assert max(Fraction(x) for x in p)>=2000
    assert all(max(map(Fraction,r["parameters"]))<2000 for r in held if r["domain"]!="linear_equation")
    # Foundation equations use small coefficients; teacher uses large ones.
    assert all(r["parameters"][0]<100 for r in held if r["domain"]=="linear_equation")
    assert all(max(map(Fraction,r["parameters"]))<100 for r in held if r["domain"]=="fraction_addition")

def test_transport_and_counterexamples():
    rows=[lesson(d,l,7,lang) for d in DOMAINS for l in LEVELS for lang in LANGS]
    assert receive(packet(rows))["accepted"]==rows
    corrupt={**rows[0],"chosen":"invalid"}
    assert len(receive(packet([corrupt]))["quarantined"])==1
    with pytest.raises(ValueError):
        lesson("unknown",1,0,"fr")
    with pytest.raises(ValueError):
        packet(rows*4)
