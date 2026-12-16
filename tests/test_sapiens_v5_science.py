from fractions import Fraction
import pytest
from super_professeur.sapiens_v5_science import generate,validate,oracle
from super_professeur.sapiens_v5_adaptive import exclusions
from super_professeur.sapiens_v4_balanced import normalize

def test_physical_references():
    assert oracle("momentum",(300,12,5))==(3600,2100)
    assert oracle("electricity",(20,3,1))==(60,180)
    assert oracle("thermal",(3,400,5))==(1200,6000)
    assert oracle("waves",(7,3,2))==(Fraction(7,3),Fraction(14,3))
    assert oracle("density",(10,3,5))==(Fraction(10,3),Fraction(50,3))
    assert oracle("energy",(300,10,25))==(3000,750)
    with pytest.raises(ValueError):oracle("energy",(3,2,100))

def test_canonical_corpus():
    rows=generate()
    report=validate(rows)
    assert report["examples"]==192 and report["contexts"]==96
    assert report["languages"]=={"fr":96,"en":96}
    assert report["formats"]=={"indexed":72,"rational":78,"exact":42}
    assert report["unknown_targets"]==6
    assert not ({normalize(r["prompt"]) for r in rows}&exclusions())
    uncertain=[r for r in rows if r["family"]=="uncertainty" and r["task"]==1]
    assert all("UNKNOWN" in r["prompt"] for r in uncertain)
    rows[0]["chosen"]="corrupted"
    with pytest.raises(ValueError):validate(rows)
    assert validate(generate())==report
