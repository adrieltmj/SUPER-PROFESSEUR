from dataclasses import replace
import pytest
from super_professeur.knowledge import SEEDS
from super_professeur.knowledge_consistency import QuantityClaim,compare,EXAMPLES,check_example,number

def claim(low,high,unit="1",context="example"):
    return QuantityClaim("object","measurement",context,low,high,unit)

def test_exact_units_and_intervals():
    assert compare(claim("1","1","m"),claim("100","100","cm"))["status"]=="equivalent"
    assert compare(claim("1/2","1/2"),claim("50","50","%"))["status"]=="equivalent"
    assert compare(claim("1","3","m"),claim("250","400","cm"))["status"]=="compatible"
    assert compare(claim("1","1","m"),claim("99","99","cm"))["status"]=="structured_conflict"
    assert compare(claim("1","2"),claim("2","3"))["status"]=="compatible"

def test_not_comparable():
    assert compare(claim("1","1","m"),claim("1","1","s"))["reason"]=="incompatible_units"
    assert compare(claim("1","1"),claim("2","2",context="other"))["status"]=="not_comparable"
    assert not compare(claim("1","1"),claim("1","1"))["scientific_truth_verified"]

@pytest.mark.parametrize("value",["nan","inf","1e3","1/0","1.2.3","1/2/3","1"*13,1.0])
def test_reject_invalid_number(value):
    with pytest.raises(ValueError):number(value)

def test_invalid_claim():
    with pytest.raises(ValueError):claim("2","1")
    with pytest.raises(ValueError):claim("1","1","unknown")
    with pytest.raises(ValueError):claim("1","1",context="")

@pytest.mark.parametrize("ident,source,expected",EXAMPLES)
def test_examples(ident,source,expected):
    r=check_example(SEEDS,ident,expected)
    assert r["status"]=="equivalent" and r["reference"]["id"]==source
    assert r["reference"]["sha256"] and not r["scientific_truth_verified"]
    wrong=replace(expected,low="999",high="999")
    assert check_example(SEEDS,ident,wrong)["status"]=="structured_conflict"

def test_reference_revision_guard():
    ident,source,expected=EXAMPLES[0]
    doc=next(d for d in SEEDS if d.id==source)
    revised=replace(doc,revision=2,body=doc.body+" Révisé.")
    rejected=replace(doc,revision=2,status="rejected")
    for changed in (revised,rejected):
        assert check_example([*SEEDS,changed],ident,expected)["status"]=="reference_unavailable"
    with pytest.raises(LookupError):check_example(SEEDS,"missing",expected)
