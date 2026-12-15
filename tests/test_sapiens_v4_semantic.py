from collections import Counter
import pytest
from super_professeur.sapiens_v4_semantic import generate,validate,oracle

@pytest.mark.parametrize("family,expected",[("budget",(130,120,90)),("workday",(130,140,70)),("shipping",(3000,3010,2990)),("blend",(130,1300,1000))])
def test_reference(family,expected):
    assert oracle(family,(100,30,10,7))==expected

def test_context_and_distractor():
    rows=generate()
    result=validate(rows)
    assert rows==generate()
    assert result["examples"]==96 and result["contexts"]==32
    assert Counter(r["language"] for r in rows)=={"en":48,"fr":48}
    assert all(r["distractor_quantity"] not in r["required_quantities"] and r["expected"]!=r["rejected_answer"] for r in rows)

def test_reject_changes():
    rows=generate();rows[0]={**rows[0],"required_quantities":[]}
    with pytest.raises(ValueError):validate(rows)
