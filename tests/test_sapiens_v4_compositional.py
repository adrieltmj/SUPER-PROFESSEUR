from fractions import Fraction
import pytest
from super_professeur.sapiens_v4_compositional import generate,validate,oracle

@pytest.mark.parametrize("family,values,expected",[
    ("repair",(10,20,25,40,5),(200,190,195)),
    ("production",(3,20,2,10,5),(80,75,15)),
    ("successive_change",(200,20,10,6,12),(240,216,210)),
    ("weighted_supply",(3,20,2,10,7),(80,87,Fraction(87,5))),
])
def test_known_values(family,values,expected):
    assert oracle(family,values)==expected

def test_balanced_groups_and_complexity():
    rows=generate()
    m=validate(rows)
    assert m["examples"]==96 and m["contexts"]==32
    assert m["languages"]=={"en":48,"fr":48}
    assert m["multi_operation_final_goals"]==32
    assert m["max_operations"]==7
    assert all(r["expected"]!=r["rejected_answer"] for r in rows)
    assert all(3<=r["operations"]<=8 for r in rows if r["task"]==2)

def test_invalid_data():
    with pytest.raises(ValueError):oracle("repair",(1,1,100,1,1))
    with pytest.raises(ValueError):oracle("production",(1,1,1,1,2))
    rows=generate();rows[0]={**rows[0],"operations":0}
    with pytest.raises(ValueError):validate(rows)
