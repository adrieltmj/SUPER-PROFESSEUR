import pytest
from super_professeur.logos_teacher import pack_curriculum, verified_examples
from super_professeur.logos_adaptive import diagnose, plan

def probes():
    return verified_examples(pack_curriculum()["validation"],"validation")

def test_all_correct():
    p={r["id"]:r["expected"] for r in probes()}
    assert all(c["correct"]==6 and c["wrong"]==c["missing"]==0 for c in diagnose(p))
    report=plan(p,32)
    assert len(report["selected"])==32
    assert len({r["id"] for r in report["selected"]})==32
    assert all(r["split"]=="train" for r in report["selected"])

def test_targeted_errors():
    p={r["id"]:("incorrect" if r["topic"]=="mean" and r["language"]=="fr" else r["expected"]) for r in probes()}
    result=plan(p,32)
    selected=result["selected"]
    assert sum(r["topic"]=="mean" and r["language"]=="fr" for r in selected)>4
    assert len({(r["topic"],r["language"]) for r in selected})==8
    assert result==plan(p,32)

def test_missing_is_uncertain():
    cells=diagnose({})
    assert all(c["missing"]==6 and c["correct"]==0 for c in cells)

def test_reject_held_out_and_invalid_budgets():
    held=verified_examples(pack_curriculum()["transfer"],"transfer")[0]
    with pytest.raises(ValueError):
        plan({held["id"]:held["expected"]})
    for budget in (0,7,193,True,12.5):
        with pytest.raises(ValueError):
            plan({},budget)

def test_full_budget():
    result=plan({},192)
    assert len(result["selected"])==192
    assert len({r["id"] for r in result["selected"]})==192
    assert result["held_out_used"] is False


def test_numeric_parser_rejects_unbounded_exponents():
    from super_professeur.logos_adaptive import _answer
    assert _answer("1e999999999", "mean") is None
    assert _answer("2/0", "mean") is None
    assert _answer("3.5 J", "kinetic_energy") == 7/2
