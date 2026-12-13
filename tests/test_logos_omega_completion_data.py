import json
from fractions import Fraction
import pytest
from super_professeur.logos_omega_corpus_freeze import export,check,PIN
from super_professeur.logos_omega_rescore import tolerant,rescore
from super_professeur.logos_omega_pretrained_pilot import partitions

def test_frozen_corpus_export(tmp_path):
    root=tmp_path/"corpus"
    m=export(root)
    assert m["corpus_sha256"]==PIN
    assert m["records"]==m["arithmetic_verified"]==14400
    assert m["protected_overlap"]==0 and not m["independent_pedagogy_review"]
    assert check(root)==m
    p=root/"manifest.json"
    changed={**m,"records":1}
    p.write_text(json.dumps(changed))
    with pytest.raises(ValueError,match="mismatch"):
        check(root)

@pytest.mark.parametrize("raw,domain,answer",[
    ("Answer: $\\boxed{\\frac{3}{4}}$","fraction_addition",Fraction(3,4)),
    ("Réponse finale : −2,5","mean",Fraction(-5,2)),
    ("Steps\nAnswer: x = -7","linear_equation",Fraction(-7)),
    ("Answer: 3\\,\\mathrm{J}","kinetic_energy",Fraction(3)),
    ("Answer: 4 m^2","rectangle_area",Fraction(4)),
    ("Answer: 5 volts","ohm_law",Fraction(5)),
])
def test_tolerant_explicit_answer(raw,domain,answer):
    assert tolerant(raw,domain)==answer

@pytest.mark.parametrize("raw,domain",[
    ("First 4\nThen 7","mean"),("Answer: 1\nCorrection: 2","mean"),
    ("Answer: 3","kinetic_energy"),("Answer: 3 W","kinetic_energy"),
    ("Answer: 1/0","mean"),("Answer: 3 or 4","mean"),
])
def test_no_guess_or_unit_inference(raw,domain):
    assert tolerant(raw,domain) is None

def test_rescore_complete_matched_scope():
    p={r["id"]:r["expected"] for rows in partitions().values() for r in rows}
    result=rescore(p)
    assert all(r["strict_correct"]==r["tolerant_correct"]==12 for r in result["metrics"].values())
    assert not result["automatic_promotion"]
    p.pop(next(iter(p)))
    with pytest.raises(ValueError):
        rescore(p)
