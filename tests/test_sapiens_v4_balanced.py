from collections import Counter
import pytest
from super_professeur.sapiens_v4_balanced import generate,validate

def test_balance_and_determinism():
    rows=generate()
    assert rows==generate()
    result=validate(rows)
    assert result["examples"]==144 and result["groups"]==48
    assert result["answer_formats"]=={"YES":48,"NO":48,"number":42,"UNKNOWN":6}
    assert Counter(r["language"] for r in rows)=={"en":72,"fr":72}
    assert result["training_performed"] is False

def test_tamper_rejected():
    rows=generate()
    rows[0]={**rows[0],"chosen":"invalid"}
    with pytest.raises(ValueError):validate(rows)

def test_numeric_and_unknown_formats():
    rows=generate()
    assert all("UNKNOWN" in r["prompt"] for r in rows if r["chosen"]=="UNKNOWN")
    assert all(r["answer_kind"]=="rational" for r in rows if r["task"]==2 and r["chosen"]!="UNKNOWN")
