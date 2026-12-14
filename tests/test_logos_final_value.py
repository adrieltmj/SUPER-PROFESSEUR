from fractions import Fraction as F
import pytest
from super_professeur.logos_final_value import extract_final, review_audit


@pytest.mark.parametrize("raw,domain,expected", [
    ("(18/6)", "fraction_addition", F(3)),
    ("E = 24 J", "kinetic_energy", F(24)),
    ("U = 1.5 V", "ohm_law", F(3,2)),
    ("2/3 + 1/3 = 1", "fraction_addition", F(1)),
    ("3/7 + 2 = 2 3/7", "fraction_addition", F(17,7)),
    (r"work" + "\n" + r"The exact value is \( \frac{2}{3} \) V.", "ohm_law", F(2,3)),
    ("work\n3", "mean", None),
    ("E = 10", "kinetic_energy", None),
    ("1**2", "mean", None),
    ("Answer: 2\nAnswer: 3", "mean", None),
    ("1/0", "mean", None),
    ("2 + 2 = 5", "fraction_addition", F(5)),
])
def test_extract(raw,domain,expected):
    assert extract_final(raw,domain) == expected


def test_review_keeps_old_score_and_never_qualifies():
    old={"strict_correct": 80, "tolerant_correct": 81, "unresolved": 1}
    item={"category":"unresolved","raw":"U = 1 V"}
    a={"protocol":"omega-internal-error-audit-v1","mode":"internal_diagnostic","cases":120,
       "models":{"base":old,"candidate":old},
       "review_cases":[{"id":"a","domain":"ohm_law","expected":"1 V","base":item,"candidate":item}]}
    r=review_audit(a)
    assert r["models"]["base"]["strict_correct"] == 80
    assert r["models"]["candidate"]["final_value_correct"] == 82
    assert r["external_gate_passed"] is False and r["reasoning_verified"] is False
    a["review_cases"]=[]
    with pytest.raises(ValueError,match="coverage"):
        review_audit(a)
