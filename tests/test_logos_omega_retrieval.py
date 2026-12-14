import json
import pytest
from super_professeur.logos_omega_retrieval import search,context

@pytest.mark.parametrize("query,concept",[
    ("Comment isoler x ?","linear_equation"),
    ("What is the arithmetic mean?","mean"),
    ("Trouver un dénominateur commun","fraction_addition"),
    ("What is energy of motion?","kinetic_energy"),
    ("Surface rectangulaire","rectangle_area"),
    ("Ohm's law","ohm_law"),
    ("Conversion des unités","physical_units"),
    ("Simplest form of a fraction","rational_number"),
    ("Whole number arithmetic","integer_arithmetic"),
    ("Quelle est l'énergie du mouvement ?","kinetic_energy"),
    ("Calculate the area of a rectangle","rectangle_area"),
    ("Comment calculer la valeur moyenne ?","mean"),
])
def test_bilingual_aliases(query,concept):
    r=search(query)
    assert r["status"]=="matched"
    assert r["matches"][0]["concept_id"]==concept
    assert not r["training_eligible"]
    assert not r["neural_embedding"]

def test_unsupported_and_ambiguous():
    for q in ("Qui est le président du pays ?", "what is photosynthesis?", "comment faire", "123 456"):
        assert search(q)["status"]=="unsupported"
    assert search("énergie cinétique et loi d'Ohm")["status"]=="ambiguous"
    assert context("énergie cinétique et loi d'Ohm")["context"]==[]

def test_context_scope_and_budget():
    r=context("energy of motion",language="en")
    assert r["status"]=="matched"
    assert r["context"][-1]["concept_id"]=="kinetic_energy"
    assert r["context"][-1]["title"]=="Classical kinetic energy"
    assert not r["documentary_claims_included"]
    assert r["context_chars"]==len(json.dumps(r["context"],ensure_ascii=False,separators=(",",":")))
    assert r["context_chars"]<=r["context_char_budget"]
    assert context("energy of motion",max_chars=128)["status"]=="budget_exceeded"
    with pytest.raises(ValueError):
        context("a",max_chars=100000)
