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
    from collections import Counter
    from super_professeur.logos_omega_corpus_freeze import review_errata
    from super_professeur.logos_omega_foundation import digest
    rows=[json.loads(line) for line in (root/"corpus.jsonl").read_text().splitlines()]
    errata=json.loads((root/"review-errata.json").read_text())
    assert errata==review_errata(rows)
    assert digest(rows)==PIN
    assert errata["records"]==64 and errata["entries_sha256"]==digest(errata["entries"])
    assert not errata["independent_review"] and not errata["training_performed"]
    expected={r["id"]:r for r in rows if r["topic"]=="ohm_law" and r["source"]=="omega-exact-teacher-v1" and Fraction(r["parameters"][1])==1}
    assert {e["row_id"] for e in errata["entries"]}==set(expected)
    assert Counter(e["language"] for e in errata["entries"])=={"fr":32,"en":32}
    for e in errata["entries"]:
        original=expected[e["row_id"]]
        assert e["original_correction"]==original["correction"]
        assert e["counterexample"]==original["counterexample"]
        assert e["canonical_problem_id"]==original["canonical_problem_id"]
        assert not e["training_eligible"]
        assert original["expected"] in e["correction"]
        assert e["misconception"]=="invalid_numeric_addition_of_resistance_and_current"
        assert ("dimensionnellement incorrect" if e["language"]=="fr" else "dimensionally invalid") in e["correction"]
        assert ("fortuitement" if e["language"]=="fr" else "happens to give") in e["correction"]
    with pytest.raises(ValueError,match="frozen corpus"):
        review_errata(rows[:-1])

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
