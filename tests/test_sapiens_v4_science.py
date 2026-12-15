from fractions import Fraction
import pytest
from super_professeur.sapiens_v4_science import generate,validate,oracle

@pytest.mark.parametrize("family,values,expected",[
    ("mechanics",(3,5,2,2),(15,Fraction(75,2),Fraction(15,2))),
    ("electricity",(3,5,2,2),(8,16,32)),
    ("thermal",(2,300,4,5),(600,2400,480)),
    ("waves",(3,5,2,2),(Fraction(3,5),Fraction(5,3),Fraction(6,5))),
    ("hydrostatics",(1000,2,3,2),(20000,60000,6000)),
    ("energy",(60,5,2,80),(300,240,60)),
])
def test_known_oracles(family,values,expected):
    assert oracle(family,values)==expected

def test_balance():
    rows=generate()
    result=validate(rows)
    assert rows==generate()
    assert result["groups"]==72 and result["examples"]==216
    assert set(result["families"].values())=={36}
    assert result["languages"]=={"en":108,"fr":108}
    assert result["formula_supplied"]==result["formula_not_supplied"]==108

def test_reject_invalid():
    with pytest.raises(ValueError):oracle("energy",(1,1,1,100))
    with pytest.raises(ValueError):oracle("mechanics",(1,0,1,1))
    rows=generate();rows[0]={**rows[0],"chosen":"999999"}
    with pytest.raises(ValueError):validate(rows)
