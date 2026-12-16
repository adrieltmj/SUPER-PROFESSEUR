import pytest
from super_professeur.sapiens_v6_methods import generate,audit,grade_method

def test_canonical_method_corpus():
    rows=generate()
    r=audit(rows)
    assert r["examples"]==320 and r["languages"]=={"en":160,"fr":160}
    assert r["with_unused_quantities"]>0
    assert all(grade_method(x,x["chosen"])["correct"] for x in rows)
    assert r["training_performed"] is False
    with pytest.raises(ValueError):audit(rows[:-1])

def test_method_and_answer_checked_separately():
    row={"question":"A box contains 5 packs of 3 items. How many items?",
         "expression":"N1*N2","expected":"15"}
    assert grade_method(row,"EXPR: N1*N2\nANSWER: 15")["correct"]
    bad=grade_method(row,"EXPR: N1+N2\nANSWER: 15")
    assert bad["answer_correct"] and not bad["consistent"] and not bad["correct"]
    assert not grade_method(row,"EXPR: N1*N2\nANSWER: 16")["correct"]
    assert not grade_method(row,"15")["correct"]
    assert not grade_method(row,"EXPR: N99*N2\nANSWER: 15")["correct"]
    assert not grade_method(row,"EXPR: N1/0\nANSWER: 15")["correct"]
